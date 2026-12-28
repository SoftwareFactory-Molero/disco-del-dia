# Arquitectura — Disco del Día

Última actualización: 2026-12-28

## Componentes

- **Frontend:** React/TypeScript (según árbol) con estética Spotify; consumo de API.
- **Backend:** FastAPI (Python 3.12) con rutas de auth, Spotify, calendario, perfil, informes y RRSS.
- **Base de datos:** SQLite (WAL) en volumen; migraciones.
- **Servicios externos:** Spotify API, Discogs (opcional), Wikipedia, y webhook/notificaciones a Hermes.
- **Planificador:** generación semanal/onboarding según configuración (proceso/planificador del backend o contenedor aparte, según despliegue).
- **Contenedores:** backend y frontend; volumen de datos; entornos test/prod separados.

## Flujo principal

1. Usuario autentica con Spotify y el backend obtiene/refresca tokens.
2. Se sincronizan artistas/top artists.
3. El planificador (o la importación) genera la semana/días con el algoritmo de scoring.
4. El frontend muestra el día actual, top-5 y detalles; el usuario cambia/aleatoriza/marca escucha.
5. Los metadatos se completan desde Discogs/Wikipedia con caché y límites.
6. Los informes y publicaciones se generan/envián según configuración.

## Datos

- Entidades: usuarios, vinculaciones/ tokens, artistas, discos/semana, entradas diarias, escucha, cachés y configuración.
- Migraciones idempotentes/compatibles; rollback de código no revierte esquema.
- Backup: SQLite consistente; restore con la app detenida o con control de bloqueos.
- Cachés: SQLite para MVP; evaluar Redis solo si el volumen lo justifica.

## API (resumen)

- `/api/auth/*`: Spotify login/callback/me.
- `/api/spotify/*`: artistas, top y sincronización.
- `/api/calendar/*`: semana/días, alternativas, cambios y escucha.
- `/api/profile/*`: perfil/preferencias.
- `/api/informes/*`: informes/contexto.
- `/api/rrss/*`: publicaciones/canales.

Detalle en OpenAPI (`/docs`) y controladores.

## Despliegue

- Compose único test/prod con `ENV_NAME`, `APP_VERSION`, `ENV_FILE` y puertos.
- Imágenes `disco-<env>-backend/frontend:<version>`; prod sin `latest`.
- Puertos test `8080/8001`, prod `8090/8101` por defecto, solo `127.0.0.1`.
- Volumen `disco-<env>_data`; `.env` de prod fuera del repo con `600`.
- Pipeline: test → verificación de contenido → merge/tag → release → smoke; rollback automático si falla.
- Backups antes de release y programados en prod.

## Externalidades y fallos

- Spotify/Discogs/Wikipedia: timeouts, reintentos limitados y caché; no dejar la app sin datos por una API caída.
- Webhook/Hermes: secreto y URL por entorno; fallos de notificación no deben bloquear el core.
- Planificador: idempotencia y re-ejecución segura; evitar duplicados de semanas.

## Seguridad y operación

- Secretos en `.env`/ambiente; nunca en repo ni cliente.
- Auth en backend; endpoints protegidos; health check.
- Logs por contenedor; backups y restore probados.
- Acceso público por proxy/Cloudflare; interno en loopback.