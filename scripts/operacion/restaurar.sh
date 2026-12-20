#!/usr/bin/env bash
# PGDATABASE debe apuntar a una base nueva y vacía, no a la instancia vigente.
set -euo pipefail
umask 077
if [[ $# != 3 || ! -r "$1" || ! -r "$2" || ! -r "$3" || -z "${PGDATABASE:-}" ]]; then
    printf 'Uso: PGDATABASE=base_vacia %s respaldo.dump.cms certificado.pem clave-privada.pem\n' "$0" >&2
    exit 2
fi
has_objects=$(psql -XAt --set ON_ERROR_STOP=1 -c "
    SELECT EXISTS (
      SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
      WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname NOT LIKE 'pg_toast%'
    )
")
if [[ "$has_objects" != f ]]; then
    printf 'La base destino contiene objetos. No se modificó.\n' >&2
    exit 2
fi
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
openssl cms -decrypt -binary -inform DER -in "$1" -recip "$2" -inkey "$3" -out "$tmp/authenticated.dump"
pg_restore --exit-on-error --single-transaction --no-owner --no-privileges \
    --dbname "$PGDATABASE" "$tmp/authenticated.dump"
printf 'Respaldo restaurado en: %s\n' "$PGDATABASE"
