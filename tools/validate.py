#!/usr/bin/env python3
"""Valida traducciones ES de Kurohyou contra las reglas del juego (v2).

Límites v2 (docs/limites-de-longitud.md):
- CSV (subtítulos): por SEGMENTO visible (separado por '、'), ES <= EN + 15 bytes,
  y el segmento ES nunca > 59 bytes. Mismo nº de separadores/placeholders/iconos.
- globals (UTF-16): por LÍNEA (separada por \\n o \\uf1xx), ES <= EN en chars.
- Latinismos prohibidos.
"""
import json, re, sys

CTRL = lambda c: (0xE000 <= ord(c) <= 0xE0FF) or (0xF100 <= ord(c) <= 0xF1FF) or (0x3000 <= ord(c) <= 0x30FF)
VIS = lambda s: ''.join(c for c in s if not CTRL(c))

SLACK = 15          # bytes extra permitidos por segmento en CSV
SEG_CAP = 59        # tope absoluto de bytes visibles por segmento (verificado en el propio EN)

LATINISMOS = re.compile(
    r'\b(celular|chamarra|playera|lentes|jugo de|ahorita|prepa\b|platic\w*|qué padre|'
    r'nomás|chido|güey|wey\b|neta\b|carro\b|chamaco|cuate|carnal\b|maneja\w*|vaqueros|'
    r'toronja|cacahuate|piyama|suéter|recámara|elevador|apartamento)\b', re.I)

def count_fmt(s):
    ph = len(re.findall(r'%[sd]', s))
    icons = sum(1 for c in s if 0xE000 <= ord(c) <= 0xE0FF)
    fx = sum(1 for c in s if 0xF100 <= ord(c) <= 0xF1FF)
    sep = s.count('、')
    nl = s.count('\n')
    return ph, icons, fx, sep, nl

def validate_entry(en, es, ctx='', mode='csv'):
    errs = []
    if es is None or es == '':
        return ['vacío' + ctx]
    a, b = count_fmt(en), count_fmt(es)
    if a[0] != b[0]: errs.append(f'{ctx} placeholders {a[0]}→{b[0]}')
    if a[1] != b[1]: errs.append(f'{ctx} iconos {a[1]}→{b[1]}')
    if a[2] != b[2]: errs.append(f'{ctx} fx {a[2]}→{b[2]}')
    if a[3] != b[3]: errs.append(f'{ctx} separadores 、 {a[3]}→{b[3]}')
    if a[4] != b[4]: errs.append(f'{ctx} saltos \\n {a[4]}→{b[4]}')

    if mode == 'csv':
        en_segs = re.split(r'、', en)
        es_segs = re.split(r'、', es)
        if len(es_segs) != len(en_segs):
            return errs  # ya reportado arriba
        for i, (e1, e2) in enumerate(zip(en_segs, es_segs)):
            L1 = len(VIS(e1).encode('utf-8'))
            L2 = len(VIS(e2).encode('utf-8'))
            if L2 > L1 + SLACK:
                errs.append(f'{ctx} seg {i}: {L1}→{L2} B (máx {L1+SLACK})')
            if L2 > SEG_CAP:
                errs.append(f'{ctx} seg {i}: {L2} B supera el tope de caja ({SEG_CAP})')
    else:  # utf16/globals: por línea, en chars
        en_segs = re.split(r'\n', en)
        es_segs = re.split(r'\n', es)
        if len(es_segs) == len(en_segs):
            for i, (e1, e2) in enumerate(zip(en_segs, es_segs)):
                if len(VIS(e2)) > len(VIS(e1)):
                    errs.append(f'{ctx} línea {i} demasiado larga: {len(VIS(e1))}→{len(VIS(e2))} chars')
        else:
            if len(VIS(es)) > len(VIS(en)):
                errs.append(f'{ctx} total demasiado largo')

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
        errs = validate_entry(item['en'], item.get('es'), ctx=str(item.get('id', item.get('off', '?')))[:24])
        total += 1
        if errs:
            bad += 1
            for e in errs[:3]:
                print('✗', e, '|', repr(item['en'][:40]), '→', repr((item.get('es') or '')[:40]))
    print(f'validadas {total}, con errores {bad}')
    sys.exit(1 if bad else 0)
