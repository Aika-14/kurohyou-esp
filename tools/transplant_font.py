#!/usr/bin/env python3
"""Transplanta la fuente de subtítulos de AlexEn64bits (con glifos ES) al ISO.

Uso:
  python3 tools/transplant_font.py --iso Kurohyou_ES_v0.7.iso \
      --font ~/kurohyou/fonts_alex/font_subtitles.pspf --out Kurohyou_ES_v0.8.iso

Ver docs/fuente-subtitulos.md para el detalle del formato.
"""
import argparse, os

KUROHYOU_OFF = 0x24ea8000
KUROHYOU_SIZE = 238828088
DIRREC_SIZE_LE = 0xd0a0   # data length del registro ISO9660 de kurohyou.cpk (LE)
DIRREC_SIZE_BE = 0xd0a4


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--iso', required=True)
    ap.add_argument('--font', required=True, help='font_subtitles.pspf de AlexEn64bits')
    ap.add_argument('--out', required=True)
    args = ap.parse_args()

    from cricodecs import cpk
    iso = bytearray(open(args.iso, 'rb').read())
    kdata = bytes(iso[KUROHYOU_OFF:KUROHYOU_OFF+KUROHYOU_SIZE])

    open('/tmp/_k.cpk', 'wb').write(kdata)
    k = cpk.load('/tmp/_k.cpk')
    ki = k.info()
    me = [e for e in ki.files if e.filename == 'movie.cpk'][0]
    mdata = open('/tmp/_k.cpk', 'rb').read()[me.file_offset:me.file_offset+me.file_size]
    open('/tmp/_m.cpk', 'wb').write(mdata)
    m = cpk.load('/tmp/_m.cpk')
    mi = m.info()
    idx = [i for i, e in enumerate(mi.files) if e.filename == 'font_subtitles.pspf'][0]
    m.replace_bytes(idx, open(args.font, 'rb').read())
    new_m = m.save_bytes()

    kidx = [i for i, e in enumerate(ki.files) if e.filename == 'movie.cpk'][0]
    k.replace_bytes(kidx, new_m)
    new_k = k.save_bytes()
    os.remove('/tmp/_k.cpk'); os.remove('/tmp/_m.cpk')

    assert KUROHYOU_OFF + len(new_k) < 0x36060000, 'no cabe antes de scaleform.cpk'
    iso[KUROHYOU_OFF:KUROHYOU_OFF+len(new_k)] = new_k

    # actualizar el tamaño en el directory record ISO9660
    assert int.from_bytes(iso[DIRREC_SIZE_LE:DIRREC_SIZE_LE+4], 'little') == KUROHYOU_SIZE
    iso[DIRREC_SIZE_LE:DIRREC_SIZE_LE+4] = len(new_k).to_bytes(4, 'little')
    iso[DIRREC_SIZE_BE:DIRREC_SIZE_BE+4] = len(new_k).to_bytes(4, 'big')

    open(args.out, 'wb').write(iso)
    print('ISO escrita:', args.out, len(iso), '| kurohyou.cpk:', len(new_k))


if __name__ == '__main__':
    main()
