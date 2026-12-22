"""La app se niega a arrancar con configuración insegura. Uso: python tests/test_config.py"""
import importlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

GOOD = {k: "x" * 40 for k in ("JWT_SECRET", "OAUTH_STATE_SECRET", "REPORTS_API_KEY", "HERMES_WEBHOOK_SECRET")}
GOOD.update(SPOTIFY_CLIENT_ID="id", SPOTIFY_CLIENT_SECRET="s", FRONTEND_URL="https://a.org",
            SPOTIFY_REDIRECT_URI="https://a.org/api/auth/callback", APP_ENV="prod")


def run(**over):
    for k in list(os.environ):
        if k in GOOD or k.startswith("APP_"):
            del os.environ[k]
    os.environ.update({**GOOD, **over})
    import settings
    importlib.reload(settings)
    try:
        settings.validate()
        return None
    except RuntimeError as e:
        return str(e)


assert run() is None, "una configuración válida debe arrancar"
assert "JWT_SECRET" in run(JWT_SECRET="mi-clave-secreta-de-jwt-para-desarrollo-cambiar-en-produccion")
assert "falta SPOTIFY_CLIENT_SECRET" in run(SPOTIFY_CLIENT_SECRET="")
assert "https://" in run(FRONTEND_URL="http://a.org")
assert "demasiado" in run(REPORTS_API_KEY="corta")
assert run(APP_ENV="prud") is not None
os.environ.pop("JWT_SECRET", None)
os.environ["APP_ENV"] = "dev"
importlib.reload(__import__("settings")); __import__("settings").validate()
print("OK: configuración validada")
