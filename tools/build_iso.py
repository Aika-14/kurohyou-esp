#!/usr/bin/env python3
"""Construye el ISO en español desde el ISO inglés (Team K4L v1.2) + traducciones. v3

v3 (docs/limites-de-longitud.md):
- CSVs de subtítulos: las líneas pueden crecer (+15 B/segmento). El scaleform.cpk se
  RECONSTRUYE con cricodecs (replace_bytes + save_bytes), que redistribuye offsets
  internos y reescribe el TOC. El CPK resultante puede crecer: detrás suyo la ISO tiene
  ~48 MB de padding a ceros (verificado), así que cabe sobradamente.
- globals.bin se parchea in-situ (sin crecer).

Uso:
  python3 tools/build_iso.py --iso kurohyou_EN.iso --tr translation/ --out Kurohyou_ES.iso
"""
import argparse, json, os, re, sys, tempfile

def utf16(s):
    return s.encode('utf-16-le')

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
    """CSV con líneas traducidas (pueden crecer)."""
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
    return ('\r\n'.join(out_lines)).encode('utf-8'), ok, fail

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--iso', required=True)
    ap.add_argument('--tr', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()

    from cricodecs import cpk as cpklib

    with open('iso_layout.json') as f:
        layout = json.load(f)
    hx = lambda s: int(s, 16)

    with open(args.iso, 'rb') as f:
        iso = bytearray(f.read())
    print('ISO EN cargada:', len(iso), 'bytes')
    k_off = hx(layout['kurohyou_cpk']['offset'])
    gb_off_abs = hx(layout['globals_bin']['absolute_offset'])
    s_off = hx(layout['scaleform_cpk']['offset'])
    gb_size = layout['globals_bin']['size']
    sf_size = layout['scaleform_cpk']['size']
    print(f'kurohyou.cpk @{k_off:#x} | globals.bin @{gb_off_abs:#x} | scaleform.cpk @{s_off:#x}')

    # --- globals (in-situ) ---
    with open(os.path.join(args.tr, 'globals.json'), encoding='utf-8') as f:
        tr = json.load(f)
    gdata = bytes(iso[gb_off_abs:gb_off_abs+gb_size])
    new_g, ok = patch_globals(gdata, tr)
    assert len(new_g) == gb_size
    iso[gb_off_abs:gb_off_abs+gb_size] = new_g

    # --- subtítulos (reconstrucción del CPK) ---
    with open(os.path.join(args.tr, 'subtitles.json'), encoding='utf-8') as f:
        tr_subs = json.load(f)
    with open(os.path.join(args.tr, 'subtitles_index.json')) as f:
        sub_index = json.load(f)  # offsets absolutos en la ISO

    # cargar el scaleform.cpk actual de la ISO:
    tdir = tempfile.mkdtemp(dir='/tmp')
    sf_path = os.path.join(tdir, 'scaleform.cpk')
    with open(sf_path, 'wb') as f:
        f.write(iso[s_off:s_off+sf_size])
    c = cpklib.load(sf_path)
    info = c.info()
    files_by_path = {e.full_path: i for i, e in enumerate(info.files)}

    tot_ok = tot_fail = n_mod = 0
    for item in tr_subs:
        rel = item['file']
        if rel not in files_by_path:
            print(f'✗ {rel} no está en el CPK', file=sys.stderr)
            continue
        idx = files_by_path[rel]
        entry = info.files[idx]
        raw = bytes(iso[s_off+entry.file_offset:s_off+entry.file_offset+entry.file_size])
        new_raw, ok, fail = rebuild_csv(raw, [(tuple(k), v) for k, v in item['lines']])
        tot_ok += ok; tot_fail += fail
        if new_raw != raw:
            c.replace_bytes(idx, new_raw)
            n_mod += 1
    print(f'subtítulos: {tot_ok} líneas, {tot_fail} fallos, CSVs modificados: {n_mod}')

    new_sf = c.save_bytes()
    print(f'scaleform.cpk reconstruido: {len(new_sf)} bytes (antes {sf_size})')
    # comprobación de espacio: tras el CPK la ISO tiene padding (verificado ~48MB libres)
    space_after = len(iso) - s_off
    if len(new_sf) > space_after:
        print('✗ el CPK no cabe en la ISO', file=sys.stderr)
        sys.exit(1)
    iso[s_off:s_off+len(new_sf)] = new_sf
    if len(new_sf) < sf_size:
        iso[s_off+len(new_sf):s_off+sf_size] = b'\x00' * (sf_size - len(new_sf))

    # --- verificación del CPK reconstruido ---
    chk_path = os.path.join(tdir, 'check.cpk')
    with open(chk_path, 'wb') as f:
        f.write(new_sf)
    c2 = cpklib.load(chk_path)
    i2 = c2.info()
    if i2.file_count != info.file_count:
        print('✗ nº de archivos cambió', file=sys.stderr)
        sys.exit(1)
    print('CPK verificado:', i2.file_count, 'archivos')

    with open(args.out, 'wb') as f:
        f.write(iso)
    print('ISO ES escrita:', args.out, len(iso), 'bytes')

if __name__ == '__main__':
    main()
