#!/usr/bin/env bash
# Restaura la base de datos de PRODUCCIÓN desde una copia. Pide confirmación y guarda antes el estado actual.
# Uso: deploy/restore.sh <fichero.db.gz>
source "$(dirname "$0")/lib.sh"
clean_env "$(cd "$(dirname "$0")" && pwd)/$(basename "$0")" "$@"
PROD=${PROD_DIR:-$HOME/Code/prod/disco-del-dia}
bk=${1:-}; [[ -f $bk ]] || die "uso: deploy/restore.sh <fichero.db.gz>  (copias en $PROD/backups)"
read -r -p "Esto SUSTITUYE la base de datos de producción por $bk. Escribe 'restaurar': " a; [[ $a == restaurar ]] || die "cancelado"
cur=$(basename "$(readlink "$PROD/current")")
export ENV_NAME=prod BACKEND_PORT=$PROD_BACKEND_PORT FRONTEND_PORT=$PROD_FRONTEND_PORT ENV_FILE=$PROD/.env APP_VERSION=$cur
step "Guardando el estado actual"; ok "$(backup_db disco-prod-backend-1 "$PROD/backups" antes-de-restaurar 30)"
dc "$PROD/current" stop -t 5 >/dev/null
docker run --rm -v disco-prod_data:/d -v "$(cd "$(dirname "$bk")" && pwd)/$(basename "$bk"):/b.gz:ro" alpine sh -c 'gunzip -c /b.gz > /d/data.db && rm -f /d/data.db-wal /d/data.db-shm && chown 10001:10001 /d/data.db'
dc "$PROD/current" up -d >/dev/null
wait_healthy disco-prod-backend-1 90 || die "no arrancó tras restaurar"
printf '\n\033[32m✔ Base de datos restaurada\033[0m\n'
