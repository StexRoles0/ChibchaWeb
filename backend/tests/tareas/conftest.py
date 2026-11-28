"""Fixtures de los management commands (D-09): ``call_command`` contra PostgreSQL con adaptadores simulados.

Los comandos llaman procedimientos de la BD que usan la fecha del servidor de PostgreSQL (``current_date``); por eso
las pruebas no congelan el reloj: pasan ``--fecha`` o ``--mes`` explícitos, y los datos son los de
``database/02_datos.sql`` (referencia: 2026-11-02).
"""

import pytest

from config.contenedor import contenedor


def pytest_collection_modifyitems(items):
    for item in items:
        if "tests/tareas" in str(item.fspath):
            item.add_marker(pytest.mark.django_db)


@pytest.fixture(autouse=True)
def _contenedor_limpio(settings, tmp_path):
    settings.SIMULAR_EXTERNOS = True
    settings.RUTA_RESPALDO = str(tmp_path / "respaldo.log")
    contenedor.cache_clear()
    yield
    contenedor.cache_clear()
