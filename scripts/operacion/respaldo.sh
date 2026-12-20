#!/usr/bin/env bash
# PGHOST, PGPORT, PGUSER, PGDATABASE y credenciales de libpq se toman del entorno.
set -euo pipefail
umask 077

if [[ $# != 2 || ! -r "$2" || -e "$1" ]]; then
    printf 'Uso: %s archivo-nuevo.dump.cms certificado.pem\n' "$0" >&2
    exit 2
fi

tmp=$(mktemp -- "${1}.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
pg_dump --format=custom --no-owner --no-privileges |
    openssl cms -encrypt -binary -aes-256-gcm -outform DER -out "$tmp" "$2"
# No reemplazar otro respaldo aunque se haya creado en paralelo.
ln -- "$tmp" "$1"
printf 'Respaldo cifrado creado: %s\n' "$1"
