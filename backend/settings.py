"""Configuración de entorno. En test/prod la app NO arranca con configuración insegura o incompleta."""
import os

APP_ENV = os.getenv("APP_ENV", "dev")          # dev | test | prod
APP_VERSION = os.getenv("APP_VERSION", "dev")  # versión desplegada (etiqueta git)

REQUIRED = (
    "SPOTIFY_CLIENT_ID", "SPOTIFY_CLIENT_SECRET", "JWT_SECRET", "OAUTH_STATE_SECRET",
    "REPORTS_API_KEY", "HERMES_WEBHOOK_SECRET", "SPOTIFY_REDIRECT_URI", "FRONTEND_URL",
)
WEAK_MARKERS = ("desarrollo", "cambiar", "changeme", "change-me", "dev-secret", "secreto")


def validate() -> None:
    if APP_ENV == "dev":
        return
    errors = []
    if APP_ENV not in ("test", "prod"):
        errors.append(f"APP_ENV debe ser dev, test o prod (es {APP_ENV!r})")
    for name in REQUIRED:
        if not os.getenv(name, "").strip():
            errors.append(f"falta {name}")
    for name in ("JWT_SECRET", "OAUTH_STATE_SECRET", "REPORTS_API_KEY", "HERMES_WEBHOOK_SECRET"):
        value = os.getenv(name, "")
        if value and (len(value) < 32 or any(m in value.lower() for m in WEAK_MARKERS)):
            errors.append(f"{name} es demasiado débil (mín. 32 caracteres y sin valores de ejemplo)")
    for name in ("SPOTIFY_REDIRECT_URI", "FRONTEND_URL"):
        if os.getenv(name, "") and not os.getenv(name, "").startswith("https://"):
            errors.append(f"{name} debe empezar por https://")
    if errors:
        raise RuntimeError("Configuración inválida para " + APP_ENV + ": " + "; ".join(errors))
