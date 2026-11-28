"""Fixtures globales. La BD de prueba se crea con los scripts de ``database/`` (proyecto de BD Avanzadas)."""

import os
from pathlib import Path

import pytest

# En el contenedor ./database se monta en /database (RUTA_BD); en local está en ../database
RUTA_BD = Path(os.environ.get("RUTA_BD", Path(__file__).resolve().parents[2] / "database"))
ARCHIVOS_BD = ("01_create.sql", "02_datos.sql", "03_procedimientos_triggers.sql", "05_roles.sql")


def aplicar_scripts(ejecutar) -> None:
    """Ejecuta cada script de ``database/`` completo con ``ejecutar(texto)``."""
    for nombre in ARCHIVOS_BD:
        ejecutar((RUTA_BD / nombre).read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """Tras crear la BD de prueba, aplica el esquema, los datos, los procedimientos y los roles."""
    from django.db import connection

    with django_db_blocker.unblock(), connection.cursor() as cursor:
        aplicar_scripts(cursor.execute)
