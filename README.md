# Tudó-Revilla, S.L. — Actualización Automática de Noticias y Web

Este repositorio mantiene actualizado automáticamente cada mañana (a las **07:00 UTC**, 08:00/09:00 en España) el archivo [`noticias.json`](./noticias.json) con noticias relevantes del sector de administración de fincas, comunidades de propietarios y vivienda en **Zaragoza, Aragón y España**.

## Cómo funciona (0 € / mes)
1. **GitHub Actions** (`.github/workflows/actualizar-noticias.yml`) ejecuta a diario `scripts/actualizar_noticias.py`.
2. El script consulta fuentes RSS públicas (Google News España), filtra únicamente noticias relevantes del sector, elimina duplicados y guarda el resultado en `noticias.json`.
3. La web corporativa (`index.html`, alojada en **Arsys**) lee automáticamente ese archivo desde su URL pública:

```text
https://raw.githubusercontent.com/dareceba-creator/tudorevilla-noticias/main/noticias.json
```

## Para el informático (despliegue en Arsys)
- Solo hay que subir `index.html` (y la carpeta `assets/` cuando se añadan las fotos definitivas) al directorio raíz del hosting en Arsys (`www.tudorevilla.com`).
- No requiere PHP, bases de datos ni tareas `cron` en Arsys.
- Las noticias se actualizan solas cada día desde GitHub sin intervención manual.
