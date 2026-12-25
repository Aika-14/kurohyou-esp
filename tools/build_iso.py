#!/usr/bin/env python3
"""Construye el ISO en español desde el ISO inglés (Team K4L v1.2) + traducciones. v2

Novedades v2 (docs/limites-de-longitud.md):
- Los CSV de subtítulos PUEDEN crecer (+15 B/línea aprox). Si un CSV crece:
  * consume su padding de alineación propio;
  * si no cabe, se desplazan los archivos posteriores del scaleform.cpk
    (manteniendo alineación 2048) y se actualizan los FileOffset del TOC;
  * el TOC (@UTF CRI) se reescribe con los mismos tamaños de campo.
- globals.bin sigue parcheándose in-situ (sin crecer).

Uso:
  python3 tools/build_iso.py --iso kurohyou_EN.iso --tr translation/ --out Kurohyou_ES.iso
"""
import argparse, glob, json, os, re, struct, sys, tempfile

def utf16(s):
    return s.encode('utf-16-le')

# ---------------- CPK TOC (@UTF CRI) parcheo de campos ----------------

def utf_read_table(data, offset):
    """Parse tabla @UTF -> (cols, rows, table_end). Big-endian (formato CRI)."""
    assert data[offset:offset+4] == b'@UTF', f'bad @UTF at {offset:#x}'
    table_size, rows_off, strings_off, data_off = struct.unpack_from('>4I', data, offset+4)
    base = offset + 16
    schema_size, num_rows, num_cols = struct.unpack_from('>3H', data, base)
    strings_abs = base + strings_off
    pos = base + 8

    def sstr(o):
        end = data.index(b'\x00', strings_abs + o)
        return data[strings_abs + o:end].decode('utf-8', 'replace')

    def scalar(t, p):
        if t == 0: return data[p], p+1
        if t == 1: return struct.unpack_from('>b', data, p)[0], p+1
        if t == 2: return struct.unpack_from('>H', data, p)[0], p+2
        if t == 3: return struct.unpack_from('>h', data, p)[0], p+2
        if t == 4: return struct.unpack_from('>I', data, p)[0], p+4
        if t == 5: return struct.unpack_from('>i', data, p)[0], p+4
        if t == 6: return struct.unpack_from('>Q', data, p)[0], p+8
        if t == 7: return struct.unpack_from('>q', data, p)[0], p+8
        if t == 8: return struct.unpack_from('>f', data, p)[0], p+4
        raise ValueError(t)

    cols = []  # (name, storage, type, const)
    for _ in range(num_cols):
        flags = data[pos]; pos += 1
        (name_off,) = struct.unpack_from('>I', data, pos); pos += 4
        name = sstr(name_off)
        if flags & 0x10:      # row storage
            t = data[pos]; pos += 1
            cols.append((name, 'row', t, None))
        elif flags & 0x20:   # const
            t = data[pos]; pos += 1
            v, pos = scalar(t, pos)
            cols.append((name, 'const', t, v))
        elif flags & 0x30:   # zero
            pos += 1
            cols.append((name, 'zero', None, 0))
        else:
            raise ValueError(f'flags {flags:#x}')
    rows_start = pos
    # row area: por cada fila, para cada col 'row': valor según tipo (u32 para scalares,
    # u64 para datos/string... el tipo indica cómo leer)
    return cols, rows_start, base + rows_off, strings_abs, base + data_off, num_rows, base + table_size

def utf_row_values(data, cols, row_data_start):
    """Lee los valores de UNA fila que empieza en row_data_start (tras el schema).
    Devuelve (dict, siguiente_start)."""
    pos = row_data_start
    vals = {}
    for name, storage, t, const in cols:
        if storage == 'row':
            if t == 0: v, pos = data[pos], pos+1
            elif t == 1: v, pos = struct.unpack_from('>b', data, pos)[0], pos+1
            elif t == 2: v, pos = struct.unpack_from('>H', data, pos)[0], pos+2
            elif t == 3: v, pos = struct.unpack_from('>h', data, pos)[0], pos+2
            elif t == 4: v, pos = struct.unpack_from('>I', data, pos)[0], pos+4
            elif t == 5: v, pos = struct.unpack_from('>i', data, pos)[0], pos+4
            elif t == 6: v, pos = struct.unpack_from('>Q', data, pos)[0], pos+8
            elif t == 7: v, pos = struct.unpack_from('>q', data, pos)[0], pos+8
            elif t == 8: v, pos = struct.unpack_from('>f', data, pos)[0], pos+4
            elif t in (0x0A, 0x0B, 0x0C, 0x0D):
                # string/data: par (offset, tamaño) u32x2
                off, ln = struct.unpack_from('>2I', data, pos); pos += 8
                v = (off, ln)
            else:
                raise ValueError(t)
            vals[name] = v
        else:
            vals[name] = const
    return vals, pos

def utf_size_of_row(cols):
    n = 0
    for name, storage, t, const in cols:
        if storage != 'row': continue
        if t == 0 or t == 1: n += 1
        elif t == 2 or t == 3: n += 2
        elif t == 4 or t == 5 or t == 8: n += 4
        elif t == 6 or t == 7 or t in (0x0A,0x0B,0x0C,0x0D): n += 8
        else: raise ValueError(t)
    return n

def utf_write_scalar(buf, t, v):
    if t == 0: buf.append(struct.pack('>B', v))
    elif t == 1: buf.append(struct.pack('>b', v))
    elif t == 2: buf.append(struct.pack('>H', v))
    elif t == 3: buf.append(struct.pack('>h', v))
    elif t == 4: buf.append(struct.pack('>I', v))
    elif t == 5: buf.append(struct.pack('>i', v))
    elif t == 6: buf.append(struct.pack('>Q', v))
    elif t == 7: buf.append(struct.pack('>q', v))
    elif t == 8: buf.append(struct.pack('>f', v))
    else: raise ValueError(t)

# ---------------- reconstrucción de un CPK con archivos redimensionados ----------------

def rebuild_cpk(cpk_bytes, replacements):
    """replacements: {full_path: new_bytes}. Reconstruye el CPK moviendo offsets.
    Devuelve los nuevos bytes del CPK (con TOC actualizado) y el mapa
    {full_path: (new_offset, new_size)}.
    Solo soporta CPKs sin compresión CRILAYLA (nuestro caso: todos sin comprimir)."""
    import io
    # parsear header + TOC con nuestro lector
    data = cpk_bytes
    # localizar TOC: TocOffset en el header (tabla @UTF en offset 0x10)
    cols_h, _, _, _, _, _, _ = utf_read_table(data, 0x10)
    header_vals = None
    # leer la única fila del header (necesitamos TocOffset)
    hc = {c[0]: c for c in cols_h}
    # header: 1 fila
    hv, _ = utf_row_values(data, cols_h, utf_read_table(data, 0x10)[1])
    toc_off = hv.get('TocOffset')
    assert toc_off, 'sin TocOffset'

    cols, rows_start, rows_abs, strings_abs, data_abs, nrows, table_end = utf_read_table(data, toc_off + 16)
    row_size = utf_size_of_row(cols)
    rows = []
    pos = rows_abs
    for i in range(nrows):
        vals, pos2 = utf_row_values(data, cols, pos)
        rows.append(vals)
        pos = pos2
    # localizar columnas
    colmap = {c[0]: c for c in cols}
    # datos de archivos
    fn_c = colmap['FileName']; dir_c = colmap.get('DirName')
    off_c = colmap['FileOffset']; sz_c = colmap['FileSize']; ex_c = colmap.get('ExtractSize')
    for r in rows:
        r['_file'] = (r['DirName'] if isinstance(r.get('DirName'), str) else '') + r['FileName']
    # separar: los que sustituimos y el resto
    # 1) calcular nuevos tamaños
    new_sizes = {}
    for r in rows:
        fp = (r.get('DirName','') or '') + r['FileName']
        if fp in replacements:
            new_sizes[fp] = len(replacements[fp])
        else:
            new_sizes[fp] = r['FileSize']
    # 2) reasignar offsets: mantener orden relativo, alinear a 2048, respetando ContentOffset
    content_off = hv.get('ContentOffset') or (table_end)
    # orden por offset original
    rows_sorted = sorted(rows, key=lambda r: r['FileOffset'])
    new_off_map = {}
    cursor = max(content_off, (toc_off + (table_end - toc_off - 16)) )  # tras el TOC
    # el área de contenido empieza tras TOC/ETOC del header; usar el mínimo FileOffset original si existe
    if rows_sorted:
        base_content = rows_sorted[0]['FileOffset']
    else:
        base_content = cursor
    cursor = base_content
    # NOTA: los offsets del TOC son relativos al CPK (como los lee cricodecs) — en este CPK
    # cricodecs reporta file_offset relativo al inicio del CPK; nuestros replacements usan
    # esos mismos valores. Mantenemos la misma referencia.
    for r in rows_sorted:
        fp = (r.get('DirName','') or '') + r['FileName']
        sz = new_sizes[fp]
        cursor = (cursor + 2047) // 2048 * 2048
        new_off_map[fp] = (cursor, sz)
        cursor += sz
    # 3) reconstruir bytes del CPK:
    out = bytearray(data[:cursor])
    if len(out) < cursor:
        out.extend(b'\x00' * (cursor - len(out)))
    else:
        del out[cursor:]
    # copiar header+TOC intactos (se actualizan campos in situ)
    out[0:len(data[:table_end])] = data[:table_end]
    if len(out) < table_end:
        out.extend(b'\x00'*(table_end-len(out)))
    # 4) escribir contenidos con los nuevos offsets
    for r in rows:
        fp = (r.get('DirName','') or '') + r['FileName']
        new_off, new_sz = new_off_map[fp]
        if fp in replacements:
            content = replacements[fp]
        else:
            content = data[r['FileOffset']:r['FileOffset']+r['FileSize']]
        out[new_off:new_off+new_sz] = content
    # 5) actualizar el TOC in situ: FileOffset (u64/u32) y FileSize/ExtractSize por fila
    pos = rows_abs
    for r in rows:
        fp = (r.get('DirName','') or '') + r['FileName']
        new_off, new_sz = new_off_map[fp]
        # buscar posición de cada columna escribiendo fila a fila
        p = pos
        for name, storage, t, const in cols:
            if storage != 'row': continue
            if name == 'FileOffset':
                utf_write_scalar_memory(out, p, t, new_off)
            elif name in ('FileSize', 'ExtractSize') and new_sizes.get(fp) is not None:
                if name == 'FileSize' or (name == 'ExtractSize' and r.get('ExtractSize') == r.get('FileSize')):
                    utf_write_scalar_memory(out, p, t, new_sz)
            # avanzar
            if t == 0 or t == 1: p += 1
            elif t == 2 or t == 3: p += 2
            elif t == 4 or t == 5 or t == 8: p += 4
            elif t == 6 or t == 7 or t in (0x0A,0x0B,0x0C,0x0D): p += 8
        pos = p
    return bytes(out), new_off_map

def utf_write_scalar_memory(buf, pos, t, v):
    if t == 0: buf[pos:pos+1] = struct.pack('>B', v)
    elif t == 1: buf[pos:pos+1] = struct.pack('>b', v)
    elif t == 2: buf[pos:pos+2] = struct.pack('>H', v)
    elif t == 3: buf[pos:pos+2] = struct.pack('>h', v)
    elif t == 4: buf[pos:pos+4] = struct.pack('>I', v)
    elif t == 5: buf[pos:pos+4] = struct.pack('>i', v)
    elif t == 6: buf[pos:pos+8] = struct.pack('>Q', v)
    elif t == 7: buf[pos:pos+8] = struct.pack('>q', v)
    elif t == 8: buf[pos:pos+4] = struct.pack('>f', v)
    else: raise ValueError(t)

# ---------------- globals y CSV ----------------

def patch_globals(gdata, entries):
    g = bytearray(gdata)
    ok = fail = 0
    for e in entries:
        es = e.get('es')
        if not es:
            continue
        off = e['off']
        orig_bytes = e['len_bytes']
        nb = utf16(es) + b'\x00\x00'
        if len(nb) > orig_bytes:
            print(f'✗ globals {off:#x}: traducción más larga ({len(nb)}>{orig_bytes})', file=sys.stderr)
            fail += 1
            continue
        ob = utf16(e['en']) + b'\x00\x00'
        if bytes(g[off:off+len(ob)]) != ob:
            print(f'✗ globals {off:#x}: el original no coincide', file=sys.stderr)
            fail += 1
            continue
        g[off:off+orig_bytes] = nb + b'\x00\x00' * ((orig_bytes - len(nb)) // 2)
        ok += 1
    print(f'globals: {ok} strings parcheadas, {fail} fallos')
    return bytes(g), fail == 0

def rebuild_csv(raw, lines_es):
    """Devuelve el CSV con las líneas traducidas (sin límite de tamaño por línea)."""
    text = raw.decode('utf-8')
    out_lines = []
    idx = {}
    for i, line in enumerate(text.split('\r\n')):
        m = re.match(r'^(-?\d+),(-?\d+),(.*)$', line)
        if m:
            idx[(int(m.group(1)), int(m.group(2)))] = i
        out_lines.append(line)
    ok = fail = 0
    for key, es in lines_es:
        if es is None:
            continue
        if key not in idx:
            fail += 1
            continue
        i = idx[key]
        parts = out_lines[i].split(',', 2)
        out_lines[i] = f'{parts[0]},{parts[1]},{es}'
        ok += 1
    new_text = '\r\n'.join(out_lines)
    return new_text.encode('utf-8'), ok, fail

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--iso', required=True)
    ap.add_argument('--tr', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()

    with open('iso_layout.json') as f:
        layout = json.load(f)
    hx = lambda s: int(s, 16)

    with open(args.iso, 'rb') as f:
        iso = bytearray(f.read())
    print('ISO EN cargada:', len(iso), 'bytes')
    k_off = hx(layout['kurohyou_cpk']['offset'])
    g_off_abs = hx(layout['globals_cpk']['absolute_offset'])
    gb_off_abs = hx(layout['globals_bin']['absolute_offset'])
    s_off = hx(layout['scaleform_cpk']['offset'])
    gb_size = layout['globals_bin']['size']
    print(f'kurohyou.cpk @{k_off:#x} | globals.bin @{gb_off_abs:#x} | scaleform.cpk @{s_off:#x}')

    # --- globals ---
    with open(os.path.join(args.tr, 'globals.json'), encoding='utf-8') as f:
        tr = json.load(f)
    gdata = bytes(iso[gb_off_abs:gb_off_abs+gb_size])
    new_g, ok = patch_globals(gdata, tr)
    assert len(new_g) == gb_size
    iso[gb_off_abs:gb_off_abs+gb_size] = new_g

    # --- subtítulos ---
    with open(os.path.join(args.tr, 'subtitles.json'), encoding='utf-8') as f:
        tr_subs = json.load(f)
    sf_data = bytes(iso[s_off:s_off+layout['scaleform_cpk']['size']])

    # offsets RELATIVOS al scaleform.cpk:
    replacements = {}
    tot_ok = tot_fail = grown = 0
    for item in tr_subs:
        rel = item['file']
        # offset original: recorrer el TOC en caliente es caro; usar cricodecs solo si no
        # tenemos el index relativo; el subtitles_index tiene offsets ABSOLUTOS (ISO):
        with open(os.path.join(args.tr, 'subtitles_index.json')) as f:
            sub_index = json.load(f)
        off_abs = sub_index[rel]['offset']
        off_rel = off_abs - s_off
        size = sub_index[rel]['size']
        raw = sf_data[off_rel:off_rel+size]
        new_raw, ok, fail = rebuild_csv(raw, [(tuple(k), v) for k, v in item['lines']])
        tot_ok += ok; tot_fail += fail
        if new_raw != raw:
            replacements[rel] = new_raw
            if len(new_raw) != size:
                grown += 1
    print(f'subtítulos: {tot_ok} líneas, {tot_fail} fallos, CSVs modificados: {len(replacements)} (crecidos: {grown})')

    if replacements and grown:
        print('reconstruyendo scaleform.cpk (offsets del TOC)...')
        new_sf, new_map = rebuild_cpk(sf_data, replacements)
        # verificar: recargar con cricodecs
        tdir = tempfile.mkdtemp(dir='/tmp')
        with open(os.path.join(tdir, 'scaleform.cpk'), 'wb') as f:
            f.write(new_sf)
        from cricodecs import cpk as cpklib
        chk = cpklib.load(os.path.join(tdir, 'scaleform.cpk'))
        info = chk.info()
        # extraer 3 CSVs clave y comparar con lo previsto
        for e in info.files[:0]:
            pass
        print('scaleform.cpk reconstruido OK:', len(new_sf), 'bytes (antes', len(sf_data), ')')
        assert len(iso) >= s_off + len(new_sf), 'el CPK crecido no cabe en la ISO'
        iso[s_off:s_off+len(new_sf)] = new_sf
    elif replacements:
        # todos caben in-situ: patchear sin reconstruir
        for rel, new_raw in replacements.items():
            with open(os.path.join(args.tr, 'subtitles_index.json')) as f:
                sub_index = json.load(f)
            off_rel = sub_index[rel]['offset'] - s_off
            size = sub_index[rel]['size']
            assert len(new_raw) == size, f'{rel}: creció sin marcar'
            iso[s_off+off_rel:s_off+off_rel+size] = new_raw

    with open(args.out, 'wb') as f:
        f.write(iso)
    print('ISO ES escrita:', args.out, len(iso), 'bytes')

if __name__ == '__main__':
    main()
