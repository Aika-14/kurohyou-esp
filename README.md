# Kurohyou ES — Traducción al español de España

Traducción **fan-made** al **español de España (ES-ES)** de *Kurohyou: Ryu ga Gotoku Shinshou*
(クロヒョウ 龍が如く新章, PSP · SEGA, 2010), también conocido como *Yakuza: Black Panther*.

Partimos del **parche inglés v1.2 de Team K4L** (https://www.teamk4l.com) y traducimos
los textos al castellano con expresiones naturales de España.

> **Nota legal:** este proyecto no distribuye ningún contenido con copyright. El parche
> requiere una copia propia del juego original japonés (NPJH-50333) y del parche inglés
> de Team K4L. Kurohyou © SEGA / syn Sophia.

## Estado del proyecto

| Componente | Fichas | Progreso |
|---|---|---|
| Subtítulos de escenas (81 CSV) | ~7.000 líneas | 🔄 en curso |
| Menús, objetos, correos, misiones (globals.bin) | ~5.000 strings | 🔄 en curso |

## Metodología

1. **Extracción**: los textos se extraen del ISO parcheado con Team K4L v1.2
   (`extract_texts.py`) con sus offsets exactos.
2. **Traducción**: cada texto se traduce en `translation/` (JSON con `en` → `es`).
   Reglas:
   - Español de España natural («móvil», «coche», «zumo», «instituto», «vale», «tío»…).
   - **Nunca alargar el texto**: cada string tiene un límite de caracteres fijado por
     la caja de texto del juego; el validador lo comprueba automáticamente.
   - Los formatos (`%s`, `%d`, `\uf10a`, `\ue000`, saltos `\n`) se preservan.
3. **Reinserción**: `build_iso.py` reinyecta las traducciones en los binarios
   manteniendo tamaños exactos y genera el ISO parcheado.
4. **Verificación**: validador automático de longitudes + comprobación de que no queden
   marcas de formato rotas.

## Uso

```bash
# 1. Extraer textos del ISO inglés (requiere kurohyou_EN.iso)
python3 extract_texts.py

# 2. Traducir: editar translation/*.json

# 3. Construir el ISO en español
python3 build_iso.py --iso kurohyou_EN.iso --out Kurohyou_ES.iso
```

## Estructura del repo

```
extract_texts.py   # extracción de textos (EN) con offsets
build_iso.py      # reinserción y generación del ISO ES
validate.py       # validador de longitudes/formatos
translation/      # archivos de traducción en curso
docs/             # notas de formato, glosario y decisiones
```

## Créditos

- **Team K4L** — parche inglés v1.2 (base de esta traducción)
- **AlexEn64bits** — referencia de formatos internos del juego
- Traducción ES-ES: proyecto comunitario
