#!/usr/bin/env python3
"""Valida un archivo de traducción JSON contra las reglas del juego:
- Longitud: cada línea/segmento traducido no puede superar el original (chars visibles).
- Formato: mismo nº de %s/%d/\uE000-\uE0FF/\uF100-\uF1FF y de '、'.
- Sin latinismos conocidos.
"""
import json, re, sys

CTRL = lambda c: (0xE000 <= ord(c) <= 0xE0FF) or (0xF100 <= ord(c) <= 0xF1FF) or (0x3000 <= ord(c) <= 0x30FF)
VIS = lambda s: ''.join(c for c in s if not CTRL(c))

LATINISMOS = re.compile(
    r'\b(celular|chamarra|playera|lentes|jugo de|ahorita|prepa\b|platic\w*|qué padre|'
    r'nomás|chido|güey|wey\b|neta\b|carro\b|chamaco|cuate|carnal\b|maneja\w*|vaqueros|'
    r'toronja|cacahuate|regresar a casa|piyama|suéter|recámara|elevador|apartamento)\b', re.I)

def count_fmt(s):
    ph = len(re.findall(r'%[sd]', s))
    icons = sum(1 for c in s if 0xE000 <= ord(c) <= 0xE0FF)
    fx = sum(1 for c in s if 0xF100 <= ord(c) <= 0xF1FF)
    sep = s.count('、')
    nl = s.count('\n')
    return ph, icons, fx, sep, nl

def validate_entry(en, es, ctx='', mode='csv'):
    # mode 'csv': longitud en bytes UTF-8 (subtítulos). mode 'utf16': en chars (globals).
    errs = []
    if es is None or es == '':
        return ['vacío' + ctx]
    # formato
    a, b = count_fmt(en), count_fmt(es)
    if a[0] != b[0]: errs.append(f'{ctx} placeholders {a[0]}→{b[0]}')
    if a[1] != b[1]: errs.append(f'{ctx} iconos {a[1]}→{b[1]}')
    if a[2] != b[2]: errs.append(f'{ctx} fx {a[2]}→{b[2]}')
    if a[3] != b[3]: errs.append(f'{ctx} separadores 、 {a[3]}→{b[3]}')
    if a[4] != b[4]: errs.append(f'{ctx} saltos \\n {a[4]}→{b[4]}')
    # longitud por segmento (líneas \n o 、) — en BYTES UTF-8 (como el motor CSV)
    en_segs = re.split(r'\n|、', en)
    es_segs = re.split(r'\n|、', es)
    if len(es_segs) == len(en_segs):
        for i, (e1, e2) in enumerate(zip(en_segs, es_segs)):
            _len = (lambda s: len(VIS(s).encode('utf-8'))) if mode == 'csv' else (lambda s: len(VIS(s)))
            if _len(e2) > _len(e1):
                errs.append(f'{ctx} línea {i} demasiado larga: {_len(e1)}→{_len(e2)}')
    else:
        # nº de segmentos ya validado arriba; fallback: total
        if len(VIS(es)) > len(VIS(en)):
            errs.append(f'{ctx} total demasiado largo')
    # latinismos
    m = LATINISMOS.search(es)
    if m:
        errs.append(f'{ctx} latinismo: {m.group(0)!r}')
    return errs

if __name__ == '__main__':
    path = sys.argv[1]
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    total, bad = 0, 0
    for item in data:
        errs = validate_entry(item['en'], item.get('es'), ctx=str(item.get('id', item.get('off', '?')))[:20])
        total += 1
        if errs:
            bad += 1
            for e in errs[:3]:
                print('✗', e, '|', repr(item['en'][:40]), '→', repr((item.get('es') or '')[:40]))
    print(f'validadas {total}, con errores {bad}')
    sys.exit(1 if bad else 0)
