# PRD — Disco del Día

Estado: **producción (v1.0.1)** + trabajo en RRSS.  
Última actualización: 2026-12-28

## Objetivo

Ayudar al usuario a descubrir música eligiendo un disco al día a partir de los artistas que sigue/lista en Spotify, con contexto útil y seguimiento de lo escuchado, sin que la decisión sea completamente aleatoria.

## Usuarios

- **Usuario personal:** conecta Spotify, importa artistas, recibe recomendaciones y marca escucha.
- **Uso individual:** una cuenta de Spotify por despliegue, con posibles múltiples usuarios en el backend.

## Alcance

### Incluye

- OAuth con Spotify y sincronización de artistas/top artists.
- Calendario semanal con disco principal y top-5 alternativas.
- Detalle de disco con metadatos, contexto histórico, canciones y enlace a Spotify.
- Acciones: cambiar disco (con límite), aleatorizar y marcar escuchado.
- Seguimiento de escucha e informes.
- Integración con Discogs/Wikipedia para metadatos/contexto (según disponibilidad).
- Canales de publicación/RRSS y notificaciones/Hermes cuando estén configurados.
- Multiusuario y despliegue Docker test/prod.

### No incluye (por ahora)

- Reproductor musical integrado.
- Sincronización automática con múltiples cuentas de Spotify.
- Recomendaciones basadas en escucha real externa si no se integra la fuente correspondiente.
- App nativa nativa; la web es instalable/PWA cuando la configuración lo permita.

## Requisitos funcionales

- **RF1 — Auth Spotify:** login/callback, gestión de tokens y refresh.
- **RF2 — Catálogo de artistas:** importar/sincronizar artistas y top artists del usuario.
- **RF3 — Semana:** generar 7 días con disco principal y alternativas; onboarding tras importar artistas.
- **RF4 — Interacción:** ver detalle, cambiar disco (regla de límite), aleatorizar y marcar escuchado.
- **RF5 — Metadatos:** portada, año, género, sello, contexto y canciones.
- **RF6 — Seguimiento:** estado por día/disco e informes.
- **RF7 — Publicación:** canales de RRSS/notificaciones configurados.

## Requisitos no funcionales

- **Privacidad:** tokens de Spotify en backend; no exponer credenciales al cliente.
- **Resiliencia:** fallos de APIs externas no deben romper la app; caché/timeouts y estados claros.
- **Coste/quotas:** respetar límites de Spotify/Discogs; caching cuando aplique.
- **UX:** responsive, estilo Spotify, claro en estados de carga/error.
- **Operación:** test/prod, backups, migraciones compatibles y rollback.

## Datos e integraciones

- SQLite para estado local (calendario, usuarios, escucha, cachés).
- Spotify API para artistas/álbumes/portadas.
- Discogs para metadatos de disco (opcional/configurable).
- Wikipedia para contexto histórico (cascada de idiomas).
- Hermes/Telegram o canales de RRSS según configuración.

## Despliegue y operación

- Test/prod con imágenes versionadas, volúmenes separados y puertos en `127.0.0.1`.
- `deploy/test.sh` y `deploy/release.sh`; backup/restore/rollback en `deploy/`.
- Migraciones compatibles hacia atrás; rollback de código no revierte esquema.
- Backups antes de release y programados en prod.

## Estado

- Prod `v1.0.1`, test `test-d1ca68c`.
- Foco actual: RRSS/publicaciones y mejora del flujo; ver Project GitHub.
- Decisiones de producto cerradas en la nota de Obsidian; las ideas abiertas viven como issues.