#!/usr/bin/env python3
"""Construye el ISO ES parcheando los CSV in-situ (mismo tamaño bytes -> no toca el TOC).

Para cada CSV traducido:
  - reconstruye las líneas con las traducciones
  - si es más corto que el original: rellena con espacios al final de la última
    línea (invisible en pantalla) hasta igualar el tamaño original
  - escribe en el offset original dentro del scaleform.cpk (sin mover nada)
"""
import json, os, struct, sys

HOME = os.path.expanduser('~/kurohyou')
SF_OFF = 0x36060000
SF_SIZE = 331379544   # tamaños del EN original


def rebuild_csv(base_bytes, tr_map):
    """Devuelve el CSV con las traducciones aplicadas (mismo nº de líneas)."""
    text = base_bytes.decode('utf-8')
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.split(nl)
    out = []
    applied = 0
    for line in lines:
        parts = line.split(',', 2)
        if len(parts) == 3:
            try:
                key = (int(parts[0]), int(parts[1]))
            except ValueError:
                out.append(line); continue
            es = tr_map.get(key)
            if es is not None:
                out.append(f'{parts[0]},{parts[1]},{es}')
                applied += 1
                continue
        out.append(line)
    return nl.join(out).encode('utf-8'), applied


def main():
    with open(os.path.join(HOME, 'kurohyou-esp/translation/subtitles.json'), encoding='utf-8') as f:
        subs = json.load(f)

    iso_src = os.path.join(HOME, 'kurohyou_EN.iso')
    iso_dst = os.path.join(HOME, 'Kurohyou_ES_v0.7.iso')

    with open(iso_src, 'rb') as f:
        iso = bytearray(f.read())

    # el CPK tal cual (sin tocar)
    sf = bytearray(iso[SF_OFF:SF_OFF+SF_SIZE])

    from cricodecs import cpk
    tmp = '/tmp/_sf_base.cpk'
    with open(tmp, 'wb') as f:
        f.write(sf)
    info = cpk.load(tmp).info()
    os.remove(tmp)
    entries = {e.full_path: e for e in info.files}

    ok = patched = skipped = 0
    problems = []
    for item in subs:
        rel = item['file']
        if rel not in entries:
            continue
        e = entries[rel]
        tr_map = {}
        for k, v in item['lines']:
            if v is not None:
                tr_map[tuple(k)] = v
        if not tr_map:
            continue
        base = bytes(sf[e.file_offset:e.file_offset+e.file_size])
        new, applied = rebuild_csv(base, tr_map)
        if new == base:
            skipped += 1
            continue
        if len(new) > e.file_size:
            problems.append((rel, len(new), e.file_size))
            continue
        # padding controlado: espacios al final de la última línea
        pad = e.file_size - len(new)
        if pad:
            nl = b'\r\n' if new.endswith(b'\r\n') else b'\n'
            body = new[:-len(nl)]
            new = body + b' ' * pad + nl
        assert len(new) == e.file_size, (rel, len(new), e.file_size)
        sf[e.file_offset:e.file_offset+e.file_size] = new
        patched += 1
        ok += applied

    if problems:
        print('PROBLEMAS (no caben):')
        for rel, n, m in problems:
            print(f'  {rel}: {n} > {m} (+{n-m})')
        sys.exit(1)

    iso[SF_OFF:SF_OFF+SF_SIZE] = sf
    with open(iso_dst, 'wb') as f:
        f.write(iso)
    print(f'CSVs parcheados in-situ: {patched} (líneas: {ok}), sin cambios: {skipped}')
    print('ISO escrita:', iso_dst, len(iso))

if __name__ == '__main__':
    main()
