#!/usr/bin/env python3
"""Importa las correcciones desde review/*.txt de vuelta a translation/subtitles.json.

Lee cada archivo review/caXX_YY.txt con el formato:

  (542,596)
  ¿Lo hacemos en serio?

  (639,703)
  ¿Cobarde、Yusuke?

y actualiza el campo 'es' de la línea correspondiente en subtitles.json.
Valida cada corrección contra las reglas del juego (longitud, separadores,
latinismos) antes de aceptarla. Las que fallan se listan y NO se aplican.

Uso:
  python3 tools/import_review.py                # valida + aplica
  python3 tools/import_review.py --dry-run     # solo valida, no escribe
"""
import argparse, glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TR = os.path.join(ROOT, 'translation', 'subtitles.json')
SRC = os.path.expanduser('~/kurohyou/texts_extracted.json')
REVIEW = os.path.join(ROOT, 'review')

sys.path.insert(0, os.path.join(ROOT, 'tools'))


def parse_review_file(path):
    """Devuelve {scene: {(t1,t2): texto}}"""
    scene = os.path.basename(path).replace('.txt', '')
    out = {}
    text = open(path, encoding='utf-8').read()
    blocks = re.split(r'\n\s*\n', text)
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        lines = block.split('\n')
        if len(lines) < 2:
            continue
        m = re.match(r'\((-?\d+),(-?\d+)\)', lines[0].strip())
        if not m:
            continue
        key = (int(m.group(1)), int(m.group(2)))
        es = '\n'.join(lines[1:]).strip()
        if es:
            out[key] = es
    return scene, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    import validate

    with open(TR, encoding='utf-8') as f:
        subs = json.load(f)
    with open(SRC, encoding='utf-8') as f:
        src = json.load(f)
    src_map = {s['file']: {(e['t1'], e['t2']): e['en'] for e in s['entries']}
               for s in src['subtitles']}

    # índice: scene -> item en subs
    sub_idx = {}
    for item in subs:
        scene = item['file'].split('/')[1]
        sub_idx[scene] = item

    applied = errors = total = 0
    for path in sorted(glob.glob(os.path.join(REVIEW, '*.txt'))):
        scene, tr_map = parse_review_file(path)
        if scene not in sub_idx:
            print(f'AVISO: {scene} no existe en subtitles.json')
            continue
        item = sub_idx[scene]
        en_map = src_map.get(item['file'], {})
        for line in item['lines']:
            key = tuple(line[0])
            if key not in tr_map:
                continue
            total += 1
            es = tr_map[key]
            if es == line[1]:
                continue  # sin cambios
            errs = validate.validate_entry(en_map.get(key, ''), es,
                                            ctx=f'{scene}:{key}', mode='csv')
            if errs:
                errors += 1
                for e in errs[:2]:
                    print('✗', e)
                continue
            line[1] = es
            applied += 1

    print(f'correcciones: {applied} aplicadas, {errors} rechazadas (de {total} revisadas)')
    if not args.dry_run and applied:
        with open(TR, 'w', encoding='utf-8') as f:
            json.dump(subs, f, ensure_ascii=False, indent=1)
        print('subtitles.json actualizado')


if __name__ == '__main__':
    main()
