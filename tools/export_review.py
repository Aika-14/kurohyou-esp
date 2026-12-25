#!/usr/bin/env python3
"""Exporta las traducciones ES a formato legible para corrección manual (review/).

Formato de salida (un archivo .txt por escena), SOLO con las líneas ya traducidas:

  (542,596)
  ¿Lo hacemos en serio?

  (639,703)
  ¿Cobarde、Yusuke?

Para corregir: edita el texto bajo cada clave (t1,t2).
No cambies las claves — son los timestamps que identifican cada línea.
Las líneas aún sin traducir no aparecen.

Después de corregir: python3 tools/import_review.py
"""
import json, os, glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TR = os.path.join(ROOT, 'translation', 'subtitles.json')
OUT = os.path.join(ROOT, 'review')

def main():
    with open(TR, encoding='utf-8') as f:
        subs = json.load(f)
    os.makedirs(OUT, exist_ok=True)
    # limpiar anteriores
    for f in glob.glob(os.path.join(OUT, '*.txt')):
        os.remove(f)
    n = 0
    for item in subs:
        rel = item['file']
        scene = rel.split('/')[1]
        lines = []
        for key, es in item['lines']:
            if es is None:
                continue
            t1, t2 = key
            lines.append(f'({t1},{t2})')
            lines.append(es)
            lines.append('')
        if not lines:
            continue
        out = os.path.join(OUT, scene + '.txt')
        with open(out, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        n += 1
    print('escenas exportadas:', n)

if __name__ == '__main__':
    main()
