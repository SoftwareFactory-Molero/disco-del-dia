# Disco del Día

App diaria que recomienda un disco de Spotify a partir de los artistas de la cuenta del usuario, con contexto del disco, seguimiento de escucha y calendario semanal. Estética inspirada en Spotify.

## Qué hace

- Login con Spotify OAuth y carga de artistas/top artists.
- Generación de la semana (7 días) con un disco principal y top-5 alternativas por día.
- Detalle del disco: portada, metadatos, contexto histórico, canciones y enlace a Spotify.
- Acciones: cambiar el disco del día (con límite), marcarlo como escuchado y aleatorizar.
- Seguimiento de discos escuchados e informes/contexto.
- Publicación en redes y otros medios según la configuración de RRSS.

## Quick start (test)

Requiere Docker Compose y un `.env` con las credenciales de Spotify (y Discogs si se usa).

```bash
git clone https://github.com/SoftwareFactory-Molero/disco-del-dia.git
cd disco-del-dia
cp .env.example .env
# editar .env: Spotify, secretos y URLs de test
./deploy/test.sh
```

`deploy/test.sh` construye, ejecuta tests, despliega test y hace smoke. Los puertos por defecto de test son frontend `8080` y backend `8001`, en `127.0.0.1`.

## Producción

El despliegue de prod se hace desde un tag sobre `main` con `./deploy/release.sh vX.Y.Z`, usando `~/Code/prod/disco-del-dia`. Los dominios públicos son `https://aod.molero.org` (prod) y `https://aod-test.molero.org` (test).

## Documentación

- [PRD](docs/PRD.md)
- [Arquitectura](docs/ARCHITECTURE.md)
- [Despliegue y operaciones](deploy/README.md)
- [Project GitHub](https://github.com/orgs/SoftwareFactory-Molero/projects/13)

## Estado

Prod `v1.0.1` y test `test-d1ca68c` activos. Hay trabajo en rama `feat/publicaciones-rrss`; no mezclarlo con `main` sin revisión y merge.

## Tareas e ideas

Ver el Project GitHub: <https://github.com/orgs/SoftwareFactory-Molero/projects/13>. Las issues son la fuente de tareas e ideas.