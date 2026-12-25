#!/usr/bin/env python3
"""Construye el ISO en español a partir del ISO inglés (Team K4L v1.2) + traducciones.

Estrategia de parcheo (igual tamaño en bytes, sin romper offsets):
- globals.bin: reemplazo in-situ de cada string UTF-16LE por su traducción,
  rellenando con \x00 hasta la longitud original de la string.
- CSV de subtítulos: reemplazo del texto de cada línea, rellenando con espacios
  al final de la línea (invisibles) hasta la longitud original.
- Los contenedores (globals.cpk → kurohyou.cpk → ISO) se parchean in-situ por offset.

Uso:
  python3 tools/build_iso.py --iso kurohyou_EN.iso --tr translation/ --out Kurohyou_ES.iso
"""
import argparse, glob, json, os, re, struct, sys, zlib

ISO_KUROHYOU_OFF = None  # se autodetecta
ISO_SCALEFORM_OFF = None

def find_in_iso(iso, magic, start, size):
    """Busca un archivo (por magic y tamaño) alineado a 2048 dentro del ISO."""
    pos = start
    while pos < len(iso) - size - 16:
        if bytes(iso[pos:pos+len(magic)]) == magic:
            return pos
        pos += 2048
    return None

def utf16(s):
    return s.encode('utf-16-le')

def patch_globals(gdata, entries):
    """Aplica traducciones a globals.bin (in-situ, igual tamaño)."""
    g = bytearray(gdata)
    ok = fail = 0
    for e in entries:
        es = e.get('es')
        if not es:
            continue
        off = e['off']
        # longitud total reservada en bytes (incluye el nulo final)
        orig_bytes = e['len_bytes']
        nb = utf16(es) + b'\x00\x00'
        if len(nb) > orig_bytes:
            print(f'✗ globals {off:#x}: traducción más larga ({len(nb)}>{orig_bytes})', file=sys.stderr)
            fail += 1
            continue
        # verificar que el original sigue ahí
        ob = utf16(e['en']) + b'\x00\x00'
        if bytes(g[off:off+len(ob)]) != ob:
            print(f'✗ globals {off:#x}: el original no coincide', file=sys.stderr)
            fail += 1
            continue
        g[off:off+orig_bytes] = nb + b'\x00\x00' * ((orig_bytes - len(nb)) // 2)
        ok += 1
    print(f'globals: {ok} strings parcheadas, {fail} fallos')
    return bytes(g), fail == 0

def patch_csv(raw, lines_es):
    """Aplica traducciones a un CSV de subtítulos (in-situ, igual tamaño)."""
    text = raw.decode('utf-8')
    orig_len = len(raw)
    # indexar líneas por (t1,t2)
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
            continue  # aún sin traducir
        if key not in idx:
            fail += 1
            continue
        i = idx[key]
        prefix, old_text = out_lines[i].rsplit(',', 1) if False else out_lines[i].split(',', 2)[0:2], out_lines[i].split(',', 2)[2]
        pad = len(old_text.encode('utf-8')) - len(es.encode('utf-8'))
        if pad < 0:
            print(f'✗ subtítulo más largo: {es!r}', file=sys.stderr)
            fail += 1
            continue
        out_lines[i] = f'{prefix[0]},{prefix[1]},{es}' + ' ' * pad
        ok += 1
    new_text = '\r\n'.join(out_lines)
    new_raw = new_text.encode('utf-8')
    assert len(new_raw) == orig_len, f'CSV cambió de tamaño: {orig_len}→{len(new_raw)}'
    return new_raw, ok, fail

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--iso', required=True, help='ISO inglés Team K4L')
    ap.add_argument('--tr', required=True, help='carpeta de traducciones JSON')
    ap.add_argument('--out', required=True, help='ISO de salida ES')
    args = ap.parse_args()

    with open(args.iso, 'rb') as f:
        iso = bytearray(f.read())
    print('ISO EN cargada:', len(iso), 'bytes')

    # --- localizar kurohyou.cpk y scaleform.cpk en la ISO ---

    with open('iso_layout.json') as f:
        import json as _json
        layout = _json.load(f)
    hx = lambda s: int(s, 16)
    k_off = hx(layout['kurohyou_cpk']['offset'])
    g_off_abs = hx(layout['globals_cpk']['absolute_offset'])
    gb_off_abs = hx(layout['globals_bin']['absolute_offset'])
    s_off = hx(layout['scaleform_cpk']['offset'])
    gb_size = layout['globals_bin']['size']
    print('kurohyou.cpk @', hex(k_off), '| globals.bin @', hex(gb_off_abs), '| scaleform.cpk @', hex(s_off))

    # --- traducción globals ---
    tr_file = os.path.join(args.tr, 'globals.json')
    with open(tr_file, encoding='utf-8') as f:
        tr = json.load(f)
    gdata = bytes(iso[gb_off_abs:gb_off_abs+gb_size])
    new_g, ok = patch_globals(gdata, tr)
    assert len(new_g) == gb_size
    iso[gb_off_abs:gb_off_abs+gb_size] = new_g

    # --- traducción subtítulos ---
    with open(os.path.join(args.tr, 'subtitles_index.json'), encoding='utf-8') as f:
        sub_index = json.load(f)  # {'file': rel, 'size': N, 'offset': off_abs}
    tr_subs_file = os.path.join(args.tr, 'subtitles.json')
    with open(tr_subs_file, encoding='utf-8') as f:
        tr_subs = json.load(f)  # [{'file': rel, 'lines': [[key, es], ...]}, ...]

    tot_ok = tot_fail = 0
    for item in tr_subs:
        rel = item['file']
        meta = sub_index[rel]
        off = meta['offset']
        size = meta['size']
        raw = bytes(iso[off:off+size])
        new_raw, ok, fail = patch_csv(raw, [(tuple(k), v) for k, v in item['lines']])
        iso[off:off+size] = new_raw
        tot_ok += ok; tot_fail += fail
    print(f'subtítulos: {tot_ok} líneas parcheadas, {tot_fail} fallos')

    with open(args.out, 'wb') as f:
        f.write(iso)
    print('ISO ES escrita:', args.out, len(iso), 'bytes')

if __name__ == '__main__':
    main()
