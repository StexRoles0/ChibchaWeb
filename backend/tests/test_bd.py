"""Comprueba que la BD de prueba se crea con los scripts de ``database/`` (esquema, datos, procedimientos y roles)."""

import pytest
from django.db import connection


def _uno(sql, params=None):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()[0]


@pytest.mark.django_db
def test_esquema_y_semilla_aplicados():
    assert _uno("SELECT count(*) FROM rol_operacion") == 11
    assert _uno("SELECT count(*) FROM usuario") == 19
    assert (
        _uno("SELECT string_agg(nombre, ',' ORDER BY id) FROM rol")
        == "Administrador,Gestión,Soporte,Facturación,Comercial"
    )


@pytest.mark.django_db
def test_no_existen_las_tablas_de_dominios_ni_migracion():
    for tabla in ("solicitud_dominio", "proceso_migracion", "entrada_log"):
        assert _uno("SELECT to_regclass(%s)", [tabla]) is None


@pytest.mark.django_db
def test_procedimientos_triggers_y_roles_creados():
    procedimientos = _uno("SELECT count(*) FROM pg_proc WHERE proname LIKE 'pr\\_%'")
    assert procedimientos == 4
    # RN-11..RN-14 y los 9 triggers de integridad de T02 (RN-15..RN-19, D-39)
    assert _uno("SELECT count(*) FROM pg_trigger WHERE tgname LIKE 'trg\\_%'") == 13
    assert _uno("SELECT count(*) FROM pg_roles WHERE rolname LIKE 'rol\\_%'") == 5


@pytest.mark.django_db
def test_la_semilla_de_tarjetas_se_descifra_con_la_clave_por_defecto(settings):
    from chibchaweb.persistencia.mapeadores._cargador import descifrar_numeros_pgp

    numeros = descifrar_numeros_pgp(list(range(1, 9)))
    assert len(numeros) == 8
    assert all(n.isdigit() and 13 <= len(n) <= 19 for n in numeros.values())
