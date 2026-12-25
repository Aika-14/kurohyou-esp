# Guía de traducción ES-ES y reglas de formato

## Reglas de longitud (¡críticas!)

El motor del juego tiene cajas de texto de ancho fijo. **La traducción nunca puede
ocupar más caracteres visibles que el original** en ningún segmento.

- En `globals.bin` las strings se dividen en líneas con `\n` (salto real, 2 bytes).
  Cada línea visible no debe superar la longitud de la línea original correspondiente.
- En los subtítulos CSV, cada entrada es una pantalla. El separador `、` (U+3001)
  actúa como salto de línea visual: el nº de `、` debe mantenerse y cada segmento
  resultante no debe superar el largo del segmento original.
- Medimos "caracteres visibles": los caracteres de control del juego no cuentan
  (`\uE000-\uE0FF`, `\uF100-\uF1FF`, `\u3000-\u30FF`), pero sí cuentan espacios y signos.

## Formatos que hay que preservar

| Marca | Significado | Ejemplo |
|---|---|---|
| `%s`, `%d` | placeholders de código | `"Ganaste %d EXP"` |
| `\uE000…\uE0FF` | iconos/botones inline | `\ue000` rodea palabras resaltadas |
| `\uF100…\uF1FF` | saltos/efectos de diálogo en correos | `\uf10a` fin de página |
| `\n` | salto de línea real | `"línea 1\nlínea 2"` |
| `、` (U+3001) | separador de línea en subtítulos | `"Hola、tío"` |
| `«»` | comillas del juego | `«Dragon Heat»` |

**Regla de oro:** el mismo número de `%s`/`%d`/`\ueXXX` y de `、` antes y después.

## Español de España — decisiones de estilo

- Registro: yakuza callejero de Kamurocho. Colquial pero sin latinismos.
- Tuteo entre pandilleros; «usted» con ancianos/jefes (igual que el original).
- Vocativos: «tío», «chaval», «viejo» (como apelativo cariñoso-despectivo).
- Palabras ES-ES: móvil, coche, zumo, instituto, vale, guay, pasta (dinero),
  liarse, molar, currar, ir a por, echar un cable, pillar, rollo, moverse rápido.
- Latinismos prohibidos: celular, carro, platicar, chamarra, playera, lentes,
  jugo, ahorita, prepa, «qué padre», manejar (por conducir), nomás, chido, güey.
- Groserías adaptadas al registro ES: «gilipollas», «cabrón», «joder», «hostias»,
  «me cago en…», «hijo de puta» — el original inglés es muy vulgar (fuck, prick,
  scumbag, bastard): mantener el nivel.
- Nombres propios: se mantienen los nombres japoneses (Tatsuya, Tenma, Yuki…).
- Lugares: Kamurocho y nombres de locales quedan como en el original inglés
  (Matsuya, Poppo, Don Quijote, Club SEGA…).

## Glosario inicial (EN → ES-ES)

| EN (Team K4L) | ES-ES |
|---|---|
| thug | matón |
| bastard | cabrón / hijo de puta (según intensidad) |
| prick / asshole | gilipollas |
| scumbag | escoria |
| punk | pandillero / chulo de mierda |
| hell / damn / fucking | (intensificador) joder, puñetero, puta… |
| get the hell outta here | ¡largo de aquí! / ¡tuje! |
| high school | instituto |
| cell phone | móvil |
| Boss | Jefe |
| heat (combate) | Heat (se deja igual; término del juego) |
| Dragon Heat | Dragon Heat (nombre propio) |
| EXP | EXP |
| yen / ¥ | yenes / ¥ |
| hostess | hostess (término del juego) |
# Entorno de build: mipc (Arch Linux, 4 núcleos, 16GB)
