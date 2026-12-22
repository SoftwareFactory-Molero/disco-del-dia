#!/usr/bin/env python3
"""Guarda el informe de un disco en la app Disco del Día.

Uso:  python3 ~/.hermes/scripts/disco_save_report.py <disc_id> < informe.md
La clave (DISCO_REPORTS_API_KEY) se lee de ~/.hermes/.env: nunca va en prompts ni logs.
Rechaza informes cortos o que parezcan la plantilla antigua.
"""
import json
import os
import sys
import urllib.error
import urllib.request

URL = os.environ.get("DISCO_REPORTS_URL", "http://127.0.0.1:8001/api/informes/save")
MIN_CHARS = 1500


def read_key() -> str:
    key = os.environ.get("DISCO_REPORTS_API_KEY", "")
    if key:
        return key
    env = os.path.join(os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes")), ".env")
    try:
        for line in open(env):
            if line.startswith("DISCO_REPORTS_API_KEY="):
                return line.split("=", 1)[1].strip().strip("'\"")
    except OSError:
        pass
    return ""


def main() -> int:
    if len(sys.argv) not in (2, 3) or not sys.argv[1].isdigit():
        print("uso: disco_save_report.py <disc_id> [fichero.md]  (sin fichero: informe por stdin)", file=sys.stderr)
        return 2
    disc_id = int(sys.argv[1])
    if len(sys.argv) == 3:
        try:
            texto = open(os.path.expanduser(sys.argv[2]), encoding="utf-8").read().strip()
        except OSError as e:
            print(f"ERROR leyendo {sys.argv[2]}: {e}", file=sys.stderr)
            return 2
    else:
        texto = sys.stdin.read().strip()
    if len(texto) < MIN_CHARS:
        print(f"RECHAZADO: informe demasiado corto ({len(texto)} < {MIN_CHARS} caracteres). Amplíalo con datos reales.", file=sys.stderr)
        return 3
    if "Un álbum que encaja en tu" in texto:
        print("RECHAZADO: parece la plantilla antigua.", file=sys.stderr)
        return 3
    key = read_key()
    if not key:
        print("ERROR: falta DISCO_REPORTS_API_KEY en ~/.hermes/.env", file=sys.stderr)
        return 4
    req = urllib.request.Request(
        URL,
        data=json.dumps({"disc_id": disc_id, "texto": texto}).encode(),
        headers={"Content-Type": "application/json", "x-api-key": key},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"OK disc_id={disc_id}: {r.read().decode()}")
            return 0
    except urllib.error.HTTPError as e:
        print(f"ERROR HTTP {e.code}: {e.read().decode()[:300]}", file=sys.stderr)
        return 5
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
