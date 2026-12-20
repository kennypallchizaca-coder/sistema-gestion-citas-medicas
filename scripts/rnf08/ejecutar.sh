#!/usr/bin/env bash
set -euo pipefail
umask 077
test_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo=$(git -C "$test_dir" rev-parse --show-toplevel)
[[ ${POSTGRES_DB:-} == *_rnf08 ]] || { echo 'Configure POSTGRES_DB con el sufijo _rnf08.' >&2; exit 2; }
export RNF08_OUTPUT="${RNF08_OUTPUT:-$(mktemp -d)}"
mkdir -p -- "$RNF08_OUTPUT"
RNF08_OUTPUT=$(cd -- "$RNF08_OUTPUT" && pwd)
export RNF08_FIXTURES="$RNF08_OUTPUT/.fixtures.json"
export RNF08_COMMIT=$(git -C "$repo" rev-parse HEAD)
# Acordar una URL local; la prueba no usa servidores de producción.
export RNF08_URL=http://127.0.0.1:58108
cd "$repo/backend"
python manage.py migrate --noinput >"$RNF08_OUTPUT/migrate.txt"
python manage.py shell <"$test_dir/sembrar.py"
python manage.py runserver --noreload 127.0.0.1:58108 >"$RNF08_OUTPUT/server.log" 2>&1 &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true; rm -f -- "$RNF08_FIXTURES"' EXIT
for _ in {1..20}; do
    if curl -fsS "${RNF08_URL}/api/docs/" >/dev/null 2>&1; then break; fi
    sleep 0.5
done
curl -fsS "${RNF08_URL}/api/docs/" >/dev/null
python "$test_dir/verificar.py"
printf 'Evidencia RNF08: %s\n' "$RNF08_OUTPUT"
