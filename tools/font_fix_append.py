#!/usr/bin/env python3
"""Arreglo de fuente SIN tocar el orden del TOC (método v0.9).

Parte de un ISO ya con las traducciones (v0.7) y produce el ISO con la fuente de
subtítulos de AlexEn64bits (glifos ¿ ¡ á é í ó ú ñ):

  1. movie.cpk nuevo = movie.cpk original con font_subtitles.pspf sustituida.
  2. Se AÑADE el movie.cpk nuevo al final de kurohyou.cpk (offset alineado 2048).
  3. ETOC e ITOC se copian detrás; se actualizan los offsets en la cabecera.
  4. Sólo se parchea la fila de movie.cpk en la TOC (FileSize/ExtractSize/FileOffset).
  5. ISO: se actualiza el directory record (data length) de kurohyou.cpk.

Uso:
  python3 tools/font_fix_append.py --iso v07.iso --font font_subtitles.pspf --out v09.iso
"""
import argparse, struct

KURO_OFF = 0x24ea8000
KURO_SIZE = 238828088
DIRREC_LE = 0xd0a0
DIRREC_BE = 0xd0a4


def utf_header(d, off):
    tbl, rowsr, strr, dtr, tname = struct.unpack_from('>5I', d, off + 4)
    ncol, rowsz = struct.unpack_from('>2H', d, off + 24)
    nrow = struct.unpack_from('>I', d, off + 28)[0]
    return dict(off=off, rows=off + 8 + rowsr, strs=off + 8 + strr,
                ncol=ncol, rowsz=rowsz, nrow=nrow, schema=off + 32)


def utf_schema(d, U):
    p = U['schema']
    out = []
    sizes = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 8, 7: 8, 8: 4, 9: 8, 10: 4, 11: 8}
    for i in range(U['ncol']):
        fl = d[p]; p += 1
        noff = None
        if fl & 0x10:
            noff = struct.unpack_from('>I', d, p)[0]; p += 4
        typ = fl & 0xF; st = (fl >> 5) & 3
        if st in (1, 3):
            p += sizes[typ]
        out.append(dict(i=i, typ=typ, st=st, noff=noff))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--iso', required=True, help='ISO con traducciones (v0.7)')
    ap.add_argument('--font', required=True, help='font_subtitles.pspf de AlexEn64bits')
    ap.add_argument('--out', required=True)
    args = ap.parse_args()

    from cricodecs import cpk
    iso = bytearray(open(args.iso, 'rb').read())
    k = bytearray(iso[KURO_OFF:KURO_OFF + KURO_SIZE])

    # --- 1) movie.cpk nuevo con la fuente de Alex ---
    open('/tmp/_k0.cpk', 'wb').write(k)
    ki = cpk.load('/tmp/_k0.cpk').info()
    me = [e for e in ki.files if e.filename == 'movie.cpk'][0]
    mdata = bytes(k[me.file_offset:me.file_offset + me.file_size])
    open('/tmp/_m0.cpk', 'wb').write(mdata)
    mi = cpk.load('/tmp/_m0.cpk').info()
    idx = [i for i, e in enumerate(mi.files) if e.filename == 'font_subtitles.pspf'][0]
    m = cpk.load('/tmp/_m0.cpk')
    m.replace_bytes(idx, open(args.font, 'rb').read())
    new_m = m.save_bytes()

    # --- 2) añadir el movie nuevo al final de kurohyou.cpk ---
    old_len = len(k)
    new_movie_abs = (old_len + 2047) // 2048 * 2048
    k.extend(b'\x00' * (new_movie_abs - len(k)))
    k += new_m
    # --- 3) ETOC e ITOC detrás ---
    etoc = bytes(k[238825472:238825472 + 320])
    itoc = bytes(k[238827520:238827520 + 568])
    etoc_off = (len(k) + 2047) // 2048 * 2048
    k += b'\x00' * (etoc_off - len(k)) + etoc
    itoc_off = (len(k) + 2047) // 2048 * 2048
    k += b'\x00' * (itoc_off - len(k)) + itoc
    end = (len(k) + 2047) // 2048 * 2048
    k += b'\x00' * (end - len(k))
    struct.pack_into('>Q', k, 0xc0, etoc_off)   # EtocOffset
    struct.pack_into('>Q', k, 0xd0, itoc_off)   # ItocOffset
    struct.pack_into('>Q', k, 0xe0, len(k))     # EnabledPackedSize
    struct.pack_into('>Q', k, 0xe8, len(k))     # EnabledDataSize

    # --- 4) parchear la fila movie.cpk de la TOC ---
    toc_off = 238823424  # TocOffset (constante en este CPK)
    U2 = utf_header(k, toc_off + 16)
    found = None
    for i in range(U2['nrow']):
        p = U2['rows'] + i * U2['rowsz']
        fn_off = struct.unpack_from('>I', k, p)[0]
        e = k.index(b'\x00', U2['strs'] + fn_off)
        if k[U2['strs'] + fn_off:e] == b'movie.cpk':
            found = p
            break
    assert found, 'no se encontró movie.cpk en la TOC'
    CONTENT_OFFSET = 2048
    struct.pack_into('>I', k, found + 4, len(new_m))     # FileSize
    struct.pack_into('>I', k, found + 8, len(new_m))     # ExtractSize
    struct.pack_into('>Q', k, found + 12, new_movie_abs - CONTENT_OFFSET)  # FileOffset relativo

    # --- escribir en el ISO ---
    assert KURO_OFF + len(k) < 0x36060000
    iso[KURO_OFF:KURO_OFF + len(k)] = k
    assert int.from_bytes(iso[DIRREC_LE:DIRREC_LE + 4], 'little') == KURO_SIZE
    iso[DIRREC_LE:DIRREC_LE + 4] = len(k).to_bytes(4, 'little')
    iso[DIRREC_BE:DIRREC_BE + 4] = len(k).to_bytes(4, 'big')
    open(args.out, 'wb').write(iso)
    print('ISO escrita:', args.out, '| kurohyou.cpk:', len(k))


if __name__ == '__main__':
    main()
