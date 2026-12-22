#!/usr/bin/env python3
"""Guarda el informe de un disco en la app Disco del Día (entorno test o prod).

Uso:  python3 ~/.hermes/scripts/disco_save_report.py <test|prod> <disc_id> [fichero.md]
Las claves (DISCO_REPORTS_API_KEY_TEST/_PROD) se leen de ~/.hermes/.env: nunca van en prompts ni logs.
Rechaza informes cortos o que parezcan la plantilla antigua.
"""
import json
import os
import sys
import urllib.error
import urllib.request

TARGETS = {
    "test": ("http://127.0.0.1:8001/api/informes/save", "DISCO_REPORTS_API_KEY_TEST"),
    "prod": ("http://127.0.0.1:8101/api/informes/save", "DISCO_REPORTS_API_KEY_PROD"),
}
MIN_CHARS = 1500


def read_key(name: str) -> str:
    if os.environ.get(name):
        return os.environ[name]
    env = os.path.join(os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes")), ".env")
    try:
        for line in open(env):
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip().strip("'\"")
    except OSError:
        pass
    return ""


def main() -> int:
    if len(sys.argv) not in (3, 4) or sys.argv[1] not in TARGETS or not sys.argv[2].isdigit():
        print("uso: disco_save_report.py <test|prod> <disc_id> [fichero.md]", file=sys.stderr)
        return 2
    url, key_name = TARGETS[sys.argv[1]]
    disc_id = int(sys.argv[2])
    if len(sys.argv) == 4:
        try:
            texto = open(os.path.expanduser(sys.argv[3]), encoding="utf-8").read().strip()
        except OSError as e:
            print(f"ERROR leyendo {sys.argv[3]}: {e}", file=sys.stderr)
            return 2
    else:
        texto = sys.stdin.read().strip()
    if len(texto) < MIN_CHARS:
        print(f"RECHAZADO: informe demasiado corto ({len(texto)} < {MIN_CHARS} caracteres). Amplíalo con datos reales.", file=sys.stderr)
        return 3
    if "Un álbum que encaja en tu" in texto:
        print("RECHAZADO: parece la plantilla antigua.", file=sys.stderr)
        return 3
    key = read_key(key_name)
    if not key:
        print(f"ERROR: falta {key_name} en ~/.hermes/.env", file=sys.stderr)
        return 4
    req = urllib.request.Request(
        url, data=json.dumps({"disc_id": disc_id, "texto": texto}).encode(),
        headers={"Content-Type": "application/json", "x-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"OK disc_id={disc_id} ({sys.argv[1]}): {r.read().decode()}")
            return 0
    except urllib.error.HTTPError as e:
        print(f"ERROR HTTP {e.code}: {e.read().decode()[:300]}", file=sys.stderr)
        return 5
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
