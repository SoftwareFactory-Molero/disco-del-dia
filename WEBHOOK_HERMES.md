# Informes de disco con Hermes

Los informes los redacta **un agente de Hermes**, no el backend (Ollama no podía investigar).

```
App (GET /api/informes/{id}, sin informe)
  └─ backend: POST firmado (HMAC V2) por disco → webhook Hermes :8644 /webhooks/disco-batch-reports
        └─ Hermes agrupa eventos (90 s) y lanza el cron job «Informes disco del día» (Copilot claude-sonnet-5.5)
              └─ el agente investiga (Wikipedia, Discogs, reseñas) y redacta el informe
                    └─ python3 ~/.hermes/scripts/disco_save_report.py <id> <fichero.md>
                          └─ POST /api/informes/save (x-api-key: REPORTS_API_KEY)
```

La app muestra «pendiente» y consulta cada 15 s hasta que el informe aparece.
Al generar una semana (`POST /api/calendar/generate-week`) se piden también los 7 informes.

## Piezas
| Pieza | Dónde |
|---|---|
| Cliente del webhook | `backend/services/hermes_webhook.py` |
| Endpoints | `backend/api/routes/informes.py` (`GET /informes/{id}`, `GET /informes/week/...`, `POST /informes/solicitar/{id}`, `POST /informes/save`) |
| Prompt del agente | `hermes_prompt.md` (copia versionada del cron job) |
| Script de guardado | `hermes_save_report.py` (copia; el activo está en `~/.hermes/scripts/`) |
| Cron job / ruta | Hermes: job `7860219019a4`, ruta `disco-batch-reports` (`hermes webhook list`) |

## Secretos (nunca en git)
- `.env` del proyecto: `HERMES_WEBHOOK_SECRET`, `REPORTS_API_KEY`, etc. (ver `.env.example`).
- `~/.hermes/.env`: `DISCO_REPORTS_API_KEY` (= `REPORTS_API_KEY`).
- El secreto del webhook también está en `~/.hermes/webhook_subscriptions.json`; si lo rotas, actualiza ambos sitios.

## Operación
- Regenerar un disco: `POST /api/informes/solicitar/{disc_id}` (autenticado).
- Ver ejecuciones: `hermes cron runs 7860219019a4`.
- El job tiene un horario anual de relleno (1 ene): solo se dispara de verdad por el webhook.
- Se guardan solo informes de ≥ 800 caracteres (backend) y ≥ 1500 (script), nunca texto de plantilla.
- Firma V2: `hmac_sha256(secret, f"{timestamp}.{body}")` en `X-Webhook-Signature-V2` + `X-Webhook-Timestamp`.
