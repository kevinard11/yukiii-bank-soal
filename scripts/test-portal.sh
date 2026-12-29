#!/bin/sh
# Semua container dan data uji hanya hidup selama tes ini.
set -eu
cd "$(dirname "$0")/.."
image=${UJIAN_IMAGE:-yukiii-ujian:local}
docker build -t "$image" .
db=""
cleanup() { if [ -n "$db" ]; then docker rm -fv "$db" >/dev/null; fi; }
trap cleanup EXIT
export SOURCE_PASSWORD=$(openssl rand -hex 24)
export PGPASSWORD=$(openssl rand -hex 24)
db=$(docker run --rm -d --network none -e POSTGRES_USER=kevinside -e POSTGRES_DB=kevinside \
    -e POSTGRES_PASSWORD="$SOURCE_PASSWORD" postgres:18-alpine)
i=0
until docker exec "$db" pg_isready -U kevinside -h 127.0.0.1 >/dev/null; do
    i=$((i+1)); test "$i" -lt 45; sleep 1
done
docker run --rm -i --network "container:$db" -e PGHOST=127.0.0.1 -e PGUSER=ujian_soal \
    -e PGDATABASE=ujian_soal -e LOCAL_CLUSTER=1 -e SOURCE_PASSWORD -e PGPASSWORD \
    "$image" python - < scripts/test-portal.py
