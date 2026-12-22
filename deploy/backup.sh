#!/usr/bin/env bash
# Copia de seguridad de la base de datos de un entorno. Uso: deploy/backup.sh [prod|test]
source "$(dirname "$0")/lib.sh"
clean_env "$(cd "$(dirname "$0")" && pwd)/$(basename "$0")" "$@"
env=${1:-prod}
case $env in
  prod) dest=$HOME/Code/prod/disco-del-dia/backups ;;
  test) dest=$HOME/Code/test/backups/disco-del-dia ;;
  *) die "uso: deploy/backup.sh [prod|test]" ;;
esac
docker inspect "disco-$env-backend-1" >/dev/null 2>&1 || die "el entorno $env no está en marcha"
f=$(backup_db "disco-$env-backend-1" "$dest" daily 30) || die "la copia falló"
echo "$(date -Iseconds) copia $env: $f"
