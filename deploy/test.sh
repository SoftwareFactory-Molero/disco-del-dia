#!/usr/bin/env bash
# Despliega el árbol de trabajo actual en TEST (aod-test.molero.org). Aquí se puede romper algo.
# Si el árbol está limpio y todo pasa, marca el contenido como "verificado en test": es el requisito para ir a prod.
# Uso: deploy/test.sh
source "$(dirname "$0")/lib.sh"
clean_env "$(cd "$(dirname "$0")" && pwd)/$(basename "$0")" "$@"
cd "$(dirname "$0")/.."
ROOT=$PWD

export ENV_NAME=test BACKEND_PORT=$TEST_BACKEND_PORT FRONTEND_PORT=$TEST_FRONTEND_PORT ENV_FILE=$ROOT/.env
[[ -f $ENV_FILE ]] || die "falta $ENV_FILE (copia .env.example y rellénalo)"
sha=$(git rev-parse --short HEAD); dirty=""; [[ -n $(git status --porcelain --untracked-files=no) ]] && dirty="-dirty"
export APP_VERSION="test-$sha$dirty"
C="disco-test-backend-1"

step "Construyendo imágenes ($APP_VERSION)"
dc "$ROOT" build --quiet || die "falló la construcción"
ok "imágenes construidas"

step "Tests dentro de la imagen"
run_image_tests "disco-test-backend:$APP_VERSION"

step "Copia de seguridad de la base de datos de test"
if docker inspect "$C" >/dev/null 2>&1; then
  ok "$(backup_db "$C" "$HOME/Code/test/backups/disco-del-dia" pre-test 7)"
else ok "primer despliegue: no hay datos que copiar"; fi

step "Desplegando en test (127.0.0.1:$FRONTEND_PORT → aod-test.molero.org)"
dc "$ROOT" up -d --remove-orphans >/dev/null
wait_healthy "$C" 90 || die "el backend no arrancó (¿configuración inválida o migración fallida?)"
ok "backend sano"

step "Pruebas de humo"
smoke "$FRONTEND_PORT" test "$APP_VERSION" "$ENV_FILE" || die "las pruebas de humo fallaron: NO queda verificado"

if [[ -n $dirty ]]; then
  printf '\n\033[33m⚠ Hay cambios sin commitear: desplegado en test, pero NO se marca como verificado para prod.\033[0m\n'
else
  tree=$(git rev-parse HEAD^{tree})
  mkdir -p "$HOME/Code/test/.verified/disco-del-dia"
  printf '%s %s %s\n' "$(date -Iseconds)" "$(git rev-parse HEAD)" "$APP_VERSION" > "$HOME/Code/test/.verified/disco-del-dia/$tree"
  printf '\n\033[32m✔ Verificado en test (contenido %s). Ya se puede publicar a prod con deploy/release.sh.\033[0m\n' "${tree:0:10}"
fi
