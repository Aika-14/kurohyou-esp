# Fuente de subtítulos: glifos ES y trasplante desde AlexEn64bits

## El problema

La fuente de subtítulos de Team K4L (`font_subtitles.pspf`, 333 792 bytes) **no tiene
glifos para «¿» y "¡"**. En su tabla de codepoints (u16 LE, base 0x10c):

- U+00BF «¿» → 0xFFFF (glifo ausente)
- U+00A1 «¡» → glifo 92 (placeholder)
- U+00E1..U+00FF (á é í ó ú ñ ü) → glifos 7,15,19,25,32,23,34 (sí existen)

Al renderizar «¿» el motor muestra un **asterisco** (glifo de fallback) — con la
hospital/Vita no crashea pero se ve feo.

## La solución (v0.8)

La fuente de AlexEn64bits (`font_subtitles.pspf`, 410 108 bytes, md5
`aa4769083c4dec60d62d3d77cc242621`) tiene los glifos ES completos. Se trasplanta:

1. `kurohyou.cpk` (en el ISO en `0x24ea8000`) → contiene `movie.cpk` (id 14).
2. Dentro de `movie.cpk`: `font_subtitles.pspf` (index 3).
3. Sustituir por la de AlexEn64bits con `cricodecs` (`replace_bytes` + `save_bytes`)
   → `movie.cpk` pasa de 2 242 744 a 2 322 432 bytes; `kurohyou.cpk` de 238 828 088 a
   238 907 392 (+79 304).
4. Escribir en el ISO a partir de `0x24ea8000` (hay ~47 MB de ceros libres antes de
   `scaleform.cpk` en `0x36060000`).
5. **Actualizar el directory record ISO9660** de `kurohyou.cpk`:
   - `data length` LE en `0xd0a0` y BE en `0xd0a4`
   - (nombre del archivo en `0xd0b7` = "kurohyou.cpk", record empieza en `0xd096`)

Verificación: md5 de la fuente dentro del ISO v0.8 == md5 de la fuente de Alex.

## Notas

- Al reconstruir el `kurohyou.cpk` con `cricodecs` se reordena el TOC (como pasa
  con el scaleform.cpk). Con el scaleform.cpk provoca **crash en el menú de escenas**
  (v0.6 → v0.7 in-place). Para `kurohyou.cpk` se asume aceptable (el juego arranca
  y las misiones funcionan), pero si apareciera algún crash raro → revisar esto.
- Las otras fuentes (`font_sr_size0/1/2.pspf`) siguen siendo las de K4L: no se han
  tocado (se usan para menús/globals, aún sin traducir).
- Para cuando se traduzca `globals.bin` habrá que revisar si esas fuentes tienen
  «¿ ¡ á é í ó ú ñ» — si no, trasplantar también las de Alex (que son las JP originales
  en el caso de size0/1/2; Alex solo modificó font_subtitles.pspf).
