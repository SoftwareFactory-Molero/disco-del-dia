#!/usr/bin/env bash
# Publica una versión ETIQUETADA en PRODUCCIÓN (aod.molero.org). Nada llega a prod si no pasó antes por test.
# Uso: deploy/release.sh vX.Y.Z
source "$(dirname "$0")/lib.sh"
clean_env "$(cd "$(dirname "$0")" && pwd)/$(basename "$0")" "$@"
TAG=${1:-}; [[ $TAG =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "uso: deploy/release.sh vX.Y.Z"
SRC=$(cd "$(dirname "$0")/.." && pwd)                       # clon donde se desarrolla (test/disco-del-dia)
PROD=${PROD_DIR:-$HOME/Code/prod/disco-del-dia}
export ENV_NAME=prod BACKEND_PORT=$PROD_BACKEND_PORT FRONTEND_PORT=$PROD_FRONTEND_PORT APP_VERSION=$TAG
export ENV_FILE=$PROD/.env
C="disco-prod-backend-1"
LOG=$PROD/releases.log

step "Comprobando requisitos de $TAG"
[[ -f $ENV_FILE ]] || die "falta $ENV_FILE"
[[ $(stat -f %Lp "$ENV_FILE") == 600 ]] || die "$ENV_FILE debe tener permisos 600"
git -C "$SRC" fetch -q origin main --tags || die "no se pudo consultar GitHub"
git -C "$SRC" rev-parse -q --verify "refs/tags/$TAG" >/dev/null || die "la etiqueta $TAG no existe"
git -C "$SRC" merge-base --is-ancestor "$TAG" origin/main || die "$TAG no está en origin/main (solo se publica lo que está en main)"
tree=$(git -C "$SRC" rev-parse "$TAG^{tree}")
[[ -f $HOME/Code/test/.verified/disco-del-dia/$tree ]] || die "este contenido NO ha pasado por test. Ejecuta deploy/test.sh sobre él (árbol limpio) y repite."
ok "etiqueta en main y contenido verificado en test"
prev=$(basename "$(readlink "$PROD/current" 2>/dev/null)" 2>/dev/null || true)
[[ $prev == "$TAG" ]] && die "$TAG ya es la versión en producción"

REL=$PROD/releases/$TAG
step "Exportando $TAG"
rm -rf "$REL"; mkdir -p "$REL"
git -C "$SRC" archive "$TAG" | tar -x -C "$REL"
ok "$REL"

step "Construyendo imágenes de $TAG"
dc "$REL" build --quiet || die "falló la construcción"
ok "construidas"

step "Tests dentro de la imagen"
run_image_tests "disco-prod-backend:$TAG"

rollback() {
  printf '\n\033[31m✗ %s\033[0m\n' "$1" >&2
  if [[ -n $prev && -d $PROD/releases/$prev ]]; then
    printf '\033[33m↩ Volviendo a %s…\033[0m\n' "$prev" >&2
    [[ -n ${bk:-} ]] && { docker compose --project-directory "$REL" -f "$REL/docker-compose.yml" stop -t 5 >/dev/null 2>&1 || true
      docker run --rm -v disco-prod_data:/d -v "$bk:/b.gz:ro" alpine sh -c 'gunzip -c /b.gz > /d/data.db && rm -f /d/data.db-wal /d/data.db-shm && chown 10001:10001 /d/data.db' >/dev/null 2>&1 \
        && echo "  base de datos restaurada desde la copia previa" >&2; }
    APP_VERSION=$prev dc "$PROD/releases/$prev" up -d --remove-orphans >/dev/null 2>&1 || true
    if wait_healthy "$C" 60 && smoke "$PROD_FRONTEND_PORT" prod "$prev" "$ENV_FILE" >/dev/null 2>&1; then
      echo "  ✓ producción restaurada y verificada en $prev" >&2
    else
      echo "  ⚠⚠ LA RESTAURACIÓN NO QUEDÓ SANA. Producción puede estar caída. Ejecuta: deploy/rollback.sh $prev  (o deploy/restore.sh)" >&2
      echo "$(date -Iseconds) CRITICO restauración de $prev fallida" >> "$LOG"
    fi
  fi
  echo "$(date -Iseconds) FALLO $TAG ($1) -> $prev" >> "$LOG"
  rm -rf "$REL"; docker rmi "disco-prod-backend:$TAG" "disco-prod-frontend:$TAG" >/dev/null 2>&1 || true   # sin restos de la versión rota
  exit 1
}

bk=""
if docker inspect "$C" >/dev/null 2>&1; then
  step "Copia de seguridad previa"
  bk=$(backup_db "$C" "$PROD/backups" "pre-$TAG" 30) || die "no se pudo hacer la copia de seguridad: NO se despliega"
  ok "$bk"
fi

step "Desplegando $TAG en producción (127.0.0.1:$FRONTEND_PORT → aod.molero.org)"
dc "$REL" up -d --remove-orphans >/dev/null || rollback "docker compose up falló"
wait_healthy "$C" 90 || rollback "el backend no quedó sano"
ok "backend sano"

step "Pruebas de humo"
smoke "$FRONTEND_PORT" prod "$TAG" "$ENV_FILE" || rollback "las pruebas de humo fallaron"

ln -sfn "$REL" "$PROD/current"
echo "$(date -Iseconds) OK $TAG (antes: ${prev:-nada})" >> "$LOG"
# conserva las 5 últimas versiones (directorios e imágenes) para poder volver atrás
ls -1t "$PROD/releases" | tail -n +6 | while read -r old; do rm -rf "$PROD/releases/$old"; docker rmi "disco-prod-backend:$old" "disco-prod-frontend:$old" >/dev/null 2>&1 || true; done
printf '\n\033[32m✔ %s en producción. Para volver atrás: deploy/rollback.sh\033[0m\n' "$TAG"
