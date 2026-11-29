#!/bin/bash
# =====================================================================
# ChibchaWeb · Script de Respaldo Automatizado (T10)
# =====================================================================
set -e

BACKUP_DIR="/app/respaldo"
FECHA=$(date +"%Y%m%d_%H%M%S")
ARCHIVO="$BACKUP_DIR/chibchaweb_$FECHA.dump"
ROLES_ARCHIVO="$BACKUP_DIR/roles_$FECHA.sql"

mkdir -p "$BACKUP_DIR"

echo "Iniciando respaldo de la base de datos chibchaweb..."
PGPASSWORD="${POSTGRES_PASSWORD:-chibcha123}" pg_dump -h "${DB_HOST:-db}" -U "${POSTGRES_USER:-chibcha}" -d "${POSTGRES_DB:-chibchaweb}" -Fc > "$ARCHIVO"

echo "Respaldando definiciones de roles y permisos..."
PGPASSWORD="${POSTGRES_PASSWORD:-chibcha123}" pg_dumpall -h "${DB_HOST:-db}" -U "${POSTGRES_USER:-chibcha}" --roles-only > "$ROLES_ARCHIVO"

echo "Respaldo completado exitosamente: $ARCHIVO"

# Política de retención: mantener solo los últimos 7 respaldos
ls -t "$BACKUP_DIR"/chibchaweb_*.dump | tail -n +8 | xargs -r rm --
ls -t "$BACKUP_DIR"/roles_*.sql | tail -n +8 | xargs -r rm --
