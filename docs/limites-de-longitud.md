# Límites de longitud reales (revisados)

## Contexto

Inicialmente imponíamos «traducción ≤ original en bytes, línea a línea». Eso era
**innecesariamente estricto** y forzaba traducciones encogidas antinaturales
(«¿Listo pa morir?»). Esta revisión documenta los límites reales verificados.

## Verificación empírica

1. **El juego no usa offsets absolutos a las líneas de los CSV.** Los subtítulos
   del propio parche Team K4L se reescribieron íntegros con longitudes distintas a
   las del original japonés y funcionan. El motor lee `inicio,fin,texto` por línea.
2. **La caja del subtítulo es lo único restrictivo.** El propio K4L tiene segmentos
   de 59–84 caracteres visibles (p. ej. `Actually、even with Ryu winning with his
   stereotypical Chinese self defence style、and his categorical violence、...`).
   El percentil 99 del corpus EN es 59 B. Por tanto: **+15 bytes sobre el EN es
   holgura razonable y segura** (nunca >59 B por segmento visible).
3. **El CSV puede crecer de tamaño total**: el CPK contenedor tiene padding de
   alineación (media ~1,2 KB por archivo). Al crecer un CSV hay que actualizar
   `FileSize` en el TOC del scaleform.cpk (tabla @UTF CRI). Los 3 CSVs con poco
   padding propio (ca05_09: 22 B, ca04_01: 179 B, ca03_06: 179 B) requieren además
   desplazar los archivos posteriores del bloque y ajustar sus offsets en el TOC.

## Reglas vigentes (v2)

| Caso | Regla |
|---|---|
| Subtítulos (CSV) | Por segmento visible (separado por `、`): **ES ≤ EN + 15 bytes**, y nunca > 59 bytes. Separadores `、`, `%s/%d`, iconos `\uE000-\uE0FF`: mismo número. Saltos `\n` en globals: igual. |
| globals.bin | Strings contiguas UTF-16LE sin holgura: parcheo in-situ, **ES ≤ EN en caracteres** (el pad va al final de línea con `\x00`). El margen se gana reorganizando el texto dentro del mismo espacio, no expandiendo. |

## Estrategia de build para CSVs crecidos (v2)

`build_iso.py` detecta CSVs cuyo tamaño crece:
- Si cabe en el padding propio del archivo → escribe y actualiza `FileSize` en el TOC.
- Si no → desplaza los archivos posteriores del mismo CPK (manteniendo alineación 2048)
  y actualiza todos los `FileOffset` afectados en el TOC.
- El TOC se reescribe con el mismo tamaño de tabla (campos u32/u64 de tamaño fijo),
  recalculando su CRC si el CPK lo lleva.
