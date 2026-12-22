# Despliegue de Disco del Día

Dos entornos en el mismo MacMini, con el mismo mecanismo (imágenes Docker, sin montar código):

| | Test | Producción |
|---|---|---|
| URL | https://aod-test.molero.org | https://aod.molero.org |
| Carpeta | `~/Code/test/disco-del-dia` (clon de trabajo) | `~/Code/prod/disco-del-dia` (versiones exportadas) |
| Puertos (solo 127.0.0.1) | web 8080 · API 8001 | web 8090 · API 8101 |
| Proyecto/volumen Docker | `disco-test` / `disco-test_data` | `disco-prod` / `disco-prod_data` |
| Se despliega | lo que haya en el árbol de trabajo | solo una etiqueta `vX.Y.Z` de `main` |
| Secretos | `.env` del repo | `~/Code/prod/disco-del-dia/.env` |
| Informes (Hermes) | ruta `disco-reports-test` | ruta `disco-reports-prod` |

## Flujo de una versión nueva
1. Trabaja en una rama y haz commits.
2. `deploy/test.sh` → construye, pasa los tests dentro de la imagen, copia la BD, despliega en test y ejecuta pruebas de humo.
   Con el árbol limpio y todo en verde, el contenido queda **marcado como verificado** (`~/Code/test/.verified/`).
3. PR y merge a `main` **sin cambiar el contenido** (fast-forward o squash: se verifica el contenido, no el commit).
4. `git tag vX.Y.Z && git push --tags`.
5. `deploy/release.sh vX.Y.Z` → comprueba que la etiqueta está en `origin/main` **y** que su contenido pasó por test; exporta la versión, copia la BD, construye, ejecuta tests, despliega, hace pruebas de humo y **si algo falla vuelve solo a la versión anterior** (y restaura la copia de la BD).

## Operación
- Volver atrás: `deploy/rollback.sh [vX.Y.Z]` (no toca datos).
- Copia de la BD: `deploy/backup.sh prod|test` (prod, además, a diario a las 04:30 con launchd; se guardan 30).
- Restaurar: `deploy/restore.sh <copia.db.gz>` (pide confirmación y guarda antes el estado actual).
- Historial: `~/Code/prod/disco-del-dia/releases.log`. Versión desplegada: `curl localhost:8090/health`.

## Reglas para no romper producción
- Las migraciones de base de datos deben ser **compatibles hacia atrás** (añadir, no borrar ni renombrar), porque el rollback del código no deshace el esquema. Si no lo son, el rollback debe acompañarse de `restore.sh`.
- Nada se edita en `~/Code/prod`: solo lo escribe `release.sh`.
- Cambiar secretos de prod = editar su `.env` y volver a ejecutar el despliegue (o `rollback.sh` a la misma versión no basta: hace falta recrear el contenedor).

## Primera vez
Ver los scripts no requieren configuración adicional salvo los `.env`, el túnel de Cloudflare
(`aod-test` → `http://127.0.0.1:8080`, `aod` → `http://127.0.0.1:8090`) y las dos redirect URIs en el panel de Spotify.
