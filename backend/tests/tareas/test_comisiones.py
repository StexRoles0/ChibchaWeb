"""RF-09 ``calcular_comisiones [--mes AAAA-MM]`` (D-09) y la baja de ``generar_cheques`` (RF-10 es manual)."""

from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from freezegun import freeze_time

from config.contenedor import contenedor


def correr(*args) -> str:
    salida = StringIO()
    call_command("calcular_comisiones", *args, stdout=salida)
    return salida.getvalue()


def de_octubre():
    return {
        c.beneficiario.codigo: c
        for c in contenedor().comisiones.listar_por_mes(__import__("datetime").date(2026, 10, 1))
    }


def test_rf09_con_mes_liquida_ese_mes_con_el_procedimiento_de_la_bd():
    assert correr("--mes", "2026-10") == "calcular_comisiones 2026-10: 4 comisiones liquidadas\n"
    octubre = de_octubre()
    assert set(octubre) == {"DIS-HLT01", "DIS-AND02", "DIS-QWP04", "DIS-LHG05"}
    assert str(octubre["DIS-QWP04"].calcular_monto()) == "10.80"
    assert all(c.nombre_categoria == "BASICO" for c in octubre.values())  # lo asigna el trigger RN-11


@freeze_time("2026-11-15 10:00:00")
def test_rf09_sin_mes_liquida_el_mes_anterior():
    assert correr() == "calcular_comisiones 2026-10: 4 comisiones liquidadas\n"


@pytest.mark.parametrize(
    ("hoy", "esperado"),
    [("2027-01-10", "2026-12"), ("2026-11-28", "2026-10"), ("2026-03-01", "2026-02"), ("2026-12-31", "2026-11")],
)
def test_rf09_el_mes_anterior_cruza_el_cambio_de_ano(hoy, esperado):
    from chibchaweb.tareas.management.commands.calcular_comisiones import mes_anterior

    with freeze_time(f"{hoy} 10:00:00"):
        assert mes_anterior() == esperado


def test_rf09_calcular_dos_veces_el_mismo_mes_es_un_error_con_el_mensaje_de_la_bd():
    correr("--mes", "2026-10")
    with pytest.raises(CommandError, match="Las comisiones de 2026-10 ya fueron calculadas"):
        correr("--mes", "2026-10")
    assert len(de_octubre()) == 4


@pytest.mark.parametrize("mes", ["2026-13", "octubre", "2026-10-01"])
def test_rf09_un_mes_invalido_es_un_error_del_comando(mes):
    with pytest.raises(CommandError, match="AAAA-MM"):
        correr("--mes", mes)


def test_rt04_con_eventos_pendientes_en_el_respaldo_no_corre():
    contenedor().gestor.respaldar("Usuario.actualizar", "{}")
    with pytest.raises(CommandError, match="eventos pendientes"):
        correr("--mes", "2026-10")
    assert de_octubre() == {}


# --- RF-10: el cheque es manual; ya no hay tarea ni línea de crontab ----------------------------------
def test_el_comando_generar_cheques_ya_no_existe():
    with pytest.raises(CommandError, match="Unknown command"):
        call_command("generar_cheques")


def test_el_crontab_ya_no_tiene_generar_cheques_y_conserva_las_otras_dos_tareas():
    lineas = [
        linea
        for linea in (Path(__file__).resolve().parents[2] / "crontab").read_text(encoding="utf-8").splitlines()
        if linea.strip() and not linea.lstrip().startswith("#")
    ]
    assert lineas == [
        "0 2 * * * python manage.py cargar_pagos",
        "0 3 1 * * python manage.py calcular_comisiones",
    ]
