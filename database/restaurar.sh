#!/bin/bash
# =====================================================================
# ChibchaWeb · Script de Restauración (T10)
# =====================================================================
set -e

ARCHIVOBACKUP="$1"

if [ -z "$ARCHIVOBACKUP" ]; then
    echo "Uso: $0 <ruta_al_archivo.dump>"
    exit 1
fi

echo "Restaurando roles de base de datos..."
# Nota: requiere archivo de roles correspondiente o ejecución administrativa
if [ -f "${ARCHIVOBACKUP%.dump}_roles.sql" ]; then
    PGPASSWORD="${POSTGRES_PASSWORD:-chibcha123}" psql -h "${DB_HOST:-db}" -U "${POSTGRES_USER:-chibcha}" -f "${ARCHIVOBACKUP%.dump}_roles.sql"
fi

echo "Restaurando base de datos chibchaweb desde $ARCHIVOBACKUP..."
PGPASSWORD="${POSTGRES_PASSWORD:-chibcha123}" pg_restore -h "${DB_HOST:-db}" -U "${POSTGRES_USER:-chibcha}" -d "${POSTGRES_DB:-chibchaweb}" --clean --if-exists "$ARCHIVOBACKUP"

echo "Restauración completada con éxito."
