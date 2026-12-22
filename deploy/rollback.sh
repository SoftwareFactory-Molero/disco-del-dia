#!/usr/bin/env bash
# Vuelve a una versión anterior de PRODUCCIÓN (por defecto, la inmediatamente anterior).
# Uso: deploy/rollback.sh [vX.Y.Z]    Los datos NO se tocan (para restaurar una copia: deploy/restore.sh).
source "$(dirname "$0")/lib.sh"
clean_env "$(cd "$(dirname "$0")" && pwd)/$(basename "$0")" "$@"
PROD=${PROD_DIR:-$HOME/Code/prod/disco-del-dia}
export ENV_NAME=prod BACKEND_PORT=$PROD_BACKEND_PORT FRONTEND_PORT=$PROD_FRONTEND_PORT ENV_FILE=$PROD/.env
cur=$(basename "$(readlink "$PROD/current")")
target=${1:-$(grep ' OK ' "$PROD/releases.log" | awk '{print $3}' | grep -vx "$cur" | tail -1)}
[[ -n $target && -d $PROD/releases/$target ]] || die "no hay versión a la que volver (disponibles: $(ls "$PROD/releases" | tr '\n' ' '))"
[[ $target == "$cur" ]] && die "ya estás en $cur"
step "Producción: $cur → $target"
export APP_VERSION=$target
dc "$PROD/releases/$target" up -d --remove-orphans >/dev/null
wait_healthy disco-prod-backend-1 90 || die "$target no arrancó"
smoke "$FRONTEND_PORT" prod "$target" "$ENV_FILE" || die "las pruebas de humo fallaron en $target"
ln -sfn "$PROD/releases/$target" "$PROD/current"
echo "$(date -Iseconds) ROLLBACK $cur -> $target" >> "$PROD/releases.log"
printf '\n\033[32m✔ Producción en %s\033[0m\n' "$target"
