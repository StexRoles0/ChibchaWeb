#!/usr/bin/env bash
# =====================================================================
# ChibchaWeb DB · Bases de Datos Avanzadas
# probar.sh — crea una BD temporal, aplica 01 → 02 → 03 → 05, corre
# pruebas.sql y borra la BD temporal. Sale con código 0 si todo pasó.
#
# Con Docker (la BD de desarrollo no se toca):
#   docker compose exec db bash /database/probar.sh
# En local (variables de libpq: PGHOST, PGPORT, PGUSER, PGPASSWORD):
#   PGHOST=localhost PGPORT=5433 PGUSER=chibcha PGPASSWORD=chibcha123 bash database/probar.sh
# =====================================================================
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PGUSER="${PGUSER:-${POSTGRES_USER:-postgres}}"
BD="chibchaweb_pruebas_$$"

psql_admin() { psql -X -q -v ON_ERROR_STOP=1 -d postgres "$@"; }

limpiar() { psql_admin -c "DROP DATABASE IF EXISTS $BD" >/dev/null 2>&1 || true; }
trap limpiar EXIT

echo "== BD temporal $BD"
psql_admin -c "CREATE DATABASE $BD"

echo "== Aplicando 01 → 02 → 03 → 05"
psql -X -q -v ON_ERROR_STOP=1 -d "$BD" -c "SET client_min_messages = warning" -f "$DIR/00_reset.sql" >/dev/null

echo "== Pruebas"
psql -X -q -P footer=off -v ON_ERROR_STOP=1 -d "$BD" -f "$DIR/pruebas.sql"
