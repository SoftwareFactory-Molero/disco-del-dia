#!/usr/bin/env bash
# Funciones comunes del pipeline de despliegue de Disco del Día.
set -euo pipefail

# Los scripts de prod no deben heredar NADA del entorno del usuario (variables de otra sesión, p. ej. las de test):
# se reejecutan solos con un entorno mínimo y los parámetros fijos del entorno de destino.
clean_env() {  # clean_env <script> <args…>
  if [[ -z ${DISCO_CLEAN_ENV:-} ]]; then
    exec env -i HOME="$HOME" PATH="$PATH" LANG="${LANG:-en_US.UTF-8}" DISCO_CLEAN_ENV=1 "$1" "${@:2}"
  fi
}
PROD_BACKEND_PORT=8101; PROD_FRONTEND_PORT=8090
TEST_BACKEND_PORT=8001; TEST_FRONTEND_PORT=8080

step() { printf '\n\033[1m▶ %s\033[0m\n' "$*"; }
ok()   { printf '  \033[32m✓\033[0m %s\n' "$*"; }
die()  { printf '\n\033[31m✗ %s\033[0m\n' "$*" >&2; exit 1; }

# Lee VAR de un fichero .env sin cargar el resto en el entorno
envval() { grep -E "^$2=" "$1" | tail -1 | cut -d= -f2- | sed -e "s/^['\"]//" -e "s/['\"]$//"; }

dc() {  # dc <dir-con-docker-compose.yml> <args…>   (requiere ENV_NAME APP_VERSION ENV_FILE BACKEND_PORT FRONTEND_PORT)
  local dir=$1; shift
  docker compose --project-directory "$dir" -f "$dir/docker-compose.yml" "$@"
}

wait_healthy() {  # wait_healthy <contenedor> <segundos>
  local c=$1 t=${2:-90} s
  for ((i = 0; i < t; i += 2)); do
    s=$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$c" 2>/dev/null || echo ausente)
    [[ $s == healthy ]] && return 0
    [[ $s == exited || $s == dead ]] && break
    sleep 2
  done
  docker logs --tail 25 "$c" 2>&1 | sed 's/^/    | /' >&2 || true
  return 1
}

# Pruebas de humo contra la app ya desplegada: smoke <puerto-frontend> <env> <versión> <fichero-env>
smoke() {
  local port=$1 env=$2 version=$3 envfile=$4 base="http://127.0.0.1:$1" fail=0
  chk() { if eval "$2"; then ok "$1"; else printf '  \033[31m✗ %s\033[0m\n' "$1"; fail=1; fi; }
  local health index asset redirect_uri
  health=$(curl -fsS -m 10 "$base/health" || echo '{}')
  chk "/health: ok, entorno=$env, versión=$version" \
      "python3 -c 'import json,sys; d=json.loads(sys.argv[1]); sys.exit(not (d.get(\"status\")==\"ok\" and d.get(\"env\")==sys.argv[2] and d.get(\"version\")==sys.argv[3]))' '$health' '$env' '$version'"
  index=$(curl -fsS -m 10 "$base/" || true)
  chk "la SPA se sirve" "[[ \"\$index\" == *'id=\"root\"'* ]]"
  asset=$(grep -oE '/assets/[^"]+\.(js|css)' <<<"$index" | head -2 || true)
  chk "assets JS/CSS responden 200" "[[ -n \"\$asset\" ]] && for a in \$asset; do [[ \$(curl -s -o /dev/null -w '%{http_code}' -m 10 \"$base\$a\") == 200 ]] || exit 1; done"
  chk "ruta desconocida cae en la SPA" "[[ \$(curl -s -o /dev/null -w '%{http_code}' -m 10 $base/no-existe) == 200 ]]"
  chk "/api/auth/status sin sesión => no autenticado" "curl -fsS -m 10 $base/api/auth/status | grep -q '\"authenticated\":false'"
  chk "API protegida devuelve 401 sin sesión" "[[ \$(curl -s -o /dev/null -w '%{http_code}' -m 10 $base/api/calendar/month) == 401 ]]"
  chk "guardar informe con clave incorrecta => 401" "[[ \$(curl -s -o /dev/null -w '%{http_code}' -m 10 -X POST -H 'x-api-key: mala' -H 'content-type: application/json' -d '{\"disc_id\":1,\"texto\":\"x\"}' $base/api/informes/save) == 401 ]]"
  redirect_uri=$(python3 -c 'import sys,urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$(envval "$envfile" SPOTIFY_REDIRECT_URI)")
  chk "login apunta a Spotify con la redirect_uri del entorno" "curl -fsS -m 10 $base/api/auth/login | grep -q 'accounts.spotify.com' && curl -fsS -m 10 $base/api/auth/login | grep -q '$redirect_uri'"
  chk "el webhook de Hermes está accesible" "[[ \$(curl -s -o /dev/null -w '%{http_code}' -m 5 http://127.0.0.1:8644/health) == 200 ]]"
  return $fail
}

# Copia consistente de la base de datos (API de backup de SQLite) -> fichero .db.gz
backup_db() {  # backup_db <contenedor-backend> <directorio-destino> <etiqueta> [conservar]
  local c=$1 dest=$2 label=$3 keep=${4:-30} f
  mkdir -p "$dest"; f="$dest/disco-$(date +%Y%m%d-%H%M%S)-$label.db"
  docker exec "$c" python -c "import sqlite3; s=sqlite3.connect('/app/data/data.db'); d=sqlite3.connect('/tmp/bk.db'); s.backup(d); d.close()" || return 1
  docker cp "$c:/tmp/bk.db" "$f" >/dev/null && docker exec "$c" rm -f /tmp/bk.db
  python3 -c "import sqlite3,sys; r=sqlite3.connect(sys.argv[1]).execute('pragma integrity_check').fetchone()[0]; sys.exit(r!='ok')" "$f" || { rm -f "$f"; return 1; }
  gzip -9 "$f"; chmod 600 "$f.gz"
  ls -1t "$dest"/disco-*.db.gz 2>/dev/null | tail -n +$((keep + 1)) | xargs -r rm -f
  echo "$f.gz"
}

run_image_tests() {  # run_image_tests <imagen>: ejecuta tests/test_*.py dentro de la imagen, sin tocar datos reales
  local img=$1 t
  for t in $(docker run --rm --entrypoint sh "$img" -c 'ls tests/test_*.py'); do
    docker run --rm -e APP_ENV=dev --entrypoint python "$img" "$t" >/tmp/disco-test.out 2>&1 \
      && ok "$t: $(tail -1 /tmp/disco-test.out)" || { cat /tmp/disco-test.out >&2; die "falló $t"; }
  done
}
