#!/usr/bin/env python3
"""Extrae todos los textos del juego Kurohyou (versión TeamK4L English 1.2)
a archivos JSON editables con offsets exactos para reinserción.

Fuentes:
  1. en_globals/globals.bin  -> strings UTF-16LE (menús, objetos, correos, misiones)
  2. en_scaleform/scaleform/*/*.csv -> subtítulos de las escenas (texto UTF-8)
"""
import json, os, re, glob
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))  # ~/kurohyou
os.chdir(ROOT)

def extract_utf16_strings(data, minlen=3):
    """Extrae strings UTF-16LE imprimibles con sus offsets."""
    results = []
    i = 0
    n = len(data)
    while i < n - 4:
        if data[i+1] == 0 and 0x20 <= data[i] < 0x7f:
            k = i
            chars = []
            while k < n - 1:
                c = data[k] | (data[k+1] << 8)
                if c == 0:
                    break
                ok = (0x20 <= c < 0x7f) or c in (
                    0xE1, 0xE9, 0xED, 0xF3, 0xFA, 0xF1, 0xBF, 0xA1, 0xFC, 0xE7,
                    0xC1, 0xC9, 0xCD, 0xD3, 0xDA, 0xD1,
                    0x2018, 0x2019, 0x201C, 0x201D, 0xA, 0x2026, 0x2122, 0xA9,
                )
                # rangos de caracteres de control del juego (\uE000-\uE0FF, \uF100-\uF1FF)
                if 0xE000 <= c <= 0xE0FF or 0xF100 <= c <= 0xF1FF or 0x3000 <= c <= 0x30FF:
                    chars.append(chr(c))
                    k += 2
                    continue
                if not ok:
                    break
                chars.append(chr(c))
                k += 2
            if len(chars) >= minlen and any(ch.isalpha() or ch.isdigit() for ch in chars):
                s = ''.join(chars)
                # solo strings con contenido alfabético de verdad (>=3 letras)
                letters = sum(1 for ch in s if ch.isalpha())
                if letters >= 3:
                    results.append((i, s, k + 2 - i))  # offset, texto, longitud total con nulo
                    i = k + 2
                    continue
        i += 2 if data[i] else 1
    return results

def main():
    out = {}

    # 1. globals.bin
    with open('en_globals/globals.bin', 'rb') as f:
        gdata = f.read()
    strings = extract_utf16_strings(gdata, 3)
    out['globals'] = [
        {'off': off, 'en': s, 'len_bytes': ln, 'len_chars': ln//2 - 1}
        for off, s, ln in strings
    ]
    print(f'globals.bin: {len(strings)} strings')

    # 2. subtítulos CSV
    subs = []
    for p in sorted(glob.glob('en_scaleform/scaleform/*/*.csv')):
        rel = p.replace('en_scaleform/', '')
        with open(p, 'rb') as f:
            raw = f.read()
        text = raw.decode('utf-8')
        entries = []
        for line in text.split('\r\n'):
            m = re.match(r'^(-?\d+),(-?\d+),(.*)$', line)
            if m and m.group(3).strip():
                entries.append({'t1': int(m.group(1)), 't2': int(m.group(2)), 'en': m.group(3)})
        subs.append({'file': rel, 'size': len(raw), 'entries': entries})
    out['subtitles'] = subs
    total_sub = sum(len(s['entries']) for s in subs)
    print(f'subtítulos: {len(subs)} archivos, {total_sub} líneas')

    with open('/home/baikal/kurohyou/texts_extracted.json', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('escrito /home/baikal/kurohyou/texts_extracted.json')

if __name__ == '__main__':
    main()
