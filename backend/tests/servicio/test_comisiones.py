"""RF-09 (cálculo mensual), RF-10 (cheque manual) y RF-11 (comisiones del distribuidor) con repositorios en memoria.

La categoría, el porcentaje y los clientes referidos los asigna el trigger RN-11 de la BD: el servicio solo orquesta y
da formato; esas reglas se prueban contra PostgreSQL en tests/persistencia y tests/web.
"""

from datetime import date
from decimal import Decimal

import pytest

from chibchaweb.dominio.cuentas import Distribuidor
from chibchaweb.dominio.errores import (
    ContingenciaActivaError,
    EstadoInvalidoError,
    NoEncontradoError,
    ReglaNegocioError,
    ValidacionError,
)
from chibchaweb.dominio.facturacion import Cheque, Comision
from chibchaweb.servicio.dto import CalculoComisionesDTO, ChequeDTO, ComisionDTO


@pytest.fixture
def otro_distribuidor(usuarios):
    d = Distribuidor("Beta Hosting", "beta@hosting.co", "6010000000", "800111222", "DIS-BETA02")
    usuarios.insertar(d)
    return d


@pytest.fixture
def crear_comision(comisiones):
    def crear(beneficiario, mes=date(2026, 10, 1), base="35.00", categoria="BASICO", porcentaje="0.10", cheque=None):
        fin = date(mes.year + (mes.month == 12), mes.month % 12 + 1, 1)
        c = Comision(
            mes,
            date.fromordinal(fin.toordinal() - 1),
            2,
            categoria,
            Decimal(porcentaje),
            beneficiario,
            base=Decimal(base),
            cheque=cheque,
        )
        comisiones.insertar(c)
        return c

    return crear


# --- RF-09 calcular_comisiones ---------------------------------------------------------------------
def test_rf09_llama_al_procedimiento_con_el_primer_dia_del_mes_y_devuelve_las_liquidadas(
    servicio_comisiones, comisiones
):
    comisiones.liquidadas_por_mes = 3
    assert servicio_comisiones.calcular_comisiones("2026-10") == CalculoComisionesDTO("2026-10", 3)
    assert comisiones.meses_calculados == [date(2026, 10, 1)]


@pytest.mark.parametrize("mes", [None, "", "2026-13", "octubre", "2026-10-01", "26-10"])
def test_rf09_formato_de_mes_invalido_es_422_en_mes_y_no_llama_a_la_bd(servicio_comisiones, comisiones, mes):
    with pytest.raises(ValidacionError) as e:
        servicio_comisiones.calcular_comisiones(mes)
    assert e.value.campo == "mes" and not comisiones.meses_calculados


def test_rf09_un_mes_ya_liquidado_lo_rechaza_la_bd_con_su_mensaje(servicio_comisiones):
    servicio_comisiones.calcular_comisiones("2026-10")
    with pytest.raises(ReglaNegocioError, match="ya fueron calculadas"):
        servicio_comisiones.calcular_comisiones("2026-10")


def test_rf09_la_contingencia_detiene_el_calculo(servicio_comisiones, comisiones):
    comisiones.fallar_con = ContingenciaActivaError("BD caída")
    with pytest.raises(ContingenciaActivaError):
        servicio_comisiones.calcular_comisiones("2026-10")


# --- consultar_comisiones (ComisionBD) --------------------------------------------------------------
def test_la_comision_se_arma_con_base_monto_y_estado_de_pago(servicio_comisiones, crear_comision, distribuidor):
    c = crear_comision(distribuidor)
    (dto,) = servicio_comisiones.consultar_comisiones()
    assert dto == ComisionDTO(
        id=c.id,
        id_distribuidor=distribuidor.id,
        distribuidor="Andes Digital",
        codigo="DIS-ANDES1",
        mes="2026-10",
        fecha_inicio="2026-10-01",
        fecha_fin="2026-10-31",
        clientes_referidos=2,
        categoria="BASICO",
        porcentaje="0.10",
        base="35.00",
        monto="3.50",
        pagada=False,
        cheque=None,
    )


def test_el_monto_redondea_half_up_y_el_premium_usa_su_porcentaje(servicio_comisiones, crear_comision, distribuidor):
    crear_comision(distribuidor, base="28.50", categoria="PREMIUM", porcentaje="0.15")
    (dto,) = servicio_comisiones.consultar_comisiones()
    assert (dto.categoria, dto.porcentaje, dto.base, dto.monto) == ("PREMIUM", "0.15", "28.50", "4.28")  # 4.275


def test_una_comision_con_cheque_esta_pagada(servicio_comisiones, crear_comision, distribuidor):
    cheque = Cheque("CHQ-2026-0200", "Andes Digital", Decimal("3.50"), date(2026, 11, 3))
    crear_comision(distribuidor, cheque=cheque)
    (dto,) = servicio_comisiones.consultar_comisiones()
    assert dto.pagada is True and dto.cheque == ChequeDTO("CHQ-2026-0200", "2026-11-03", "3.50")


def test_el_listado_va_por_mes_descendente_y_luego_por_nombre_del_distribuidor(
    servicio_comisiones, crear_comision, distribuidor, otro_distribuidor
):
    crear_comision(distribuidor, mes=date(2026, 9, 1))
    crear_comision(otro_distribuidor, mes=date(2026, 10, 1))
    crear_comision(distribuidor, mes=date(2026, 10, 1))
    assert [(c.mes, c.distribuidor) for c in servicio_comisiones.consultar_comisiones()] == [
        ("2026-10", "Andes Digital"),
        ("2026-10", "Beta Hosting"),
        ("2026-09", "Andes Digital"),
    ]


def test_el_filtro_por_mes_y_un_mes_invalido(servicio_comisiones, crear_comision, distribuidor):
    crear_comision(distribuidor, mes=date(2026, 9, 1))
    crear_comision(distribuidor, mes=date(2026, 10, 1))
    assert [c.mes for c in servicio_comisiones.consultar_comisiones("2026-09")] == ["2026-09"]
    assert servicio_comisiones.consultar_comisiones("2026-08") == []
    assert len(servicio_comisiones.consultar_comisiones("")) == 2
    assert len(servicio_comisiones.consultar_comisiones(None)) == 2
    with pytest.raises(ValidacionError) as e:
        servicio_comisiones.consultar_comisiones("2026/09")
    assert e.value.campo == "mes"


# --- RF-11 comisiones del distribuidor --------------------------------------------------------------
def test_rf11_el_distribuidor_solo_ve_las_suyas_con_el_mes_descendente(
    servicio_comisiones, crear_comision, distribuidor, otro_distribuidor
):
    crear_comision(distribuidor, mes=date(2026, 9, 1))
    crear_comision(distribuidor, mes=date(2026, 10, 1))
    crear_comision(otro_distribuidor, mes=date(2026, 10, 1))
    suyas = servicio_comisiones.consultar_comisiones_de_distribuidor(distribuidor.id)
    assert [(c.mes, c.id_distribuidor) for c in suyas] == [("2026-10", distribuidor.id), ("2026-09", distribuidor.id)]
    assert servicio_comisiones.consultar_comisiones_de_distribuidor(999) == []


# --- RF-10 registrar_cheque -------------------------------------------------------------------------
def test_rf10_registra_el_cheque_a_nombre_del_distribuidor_por_el_monto_de_la_comision(
    servicio_comisiones, comisiones, crear_comision, distribuidor
):
    c = crear_comision(distribuidor)
    r = servicio_comisiones.registrar_cheque(c.id, "CHQ-2026-0200", date(2026, 11, 3))
    assert r == ChequeDTO("CHQ-2026-0200", "2026-11-03", "3.50")
    assert c.cheque.beneficiario == "Andes Digital" and comisiones.cheques_registrados == [c.id]
    assert servicio_comisiones.consultar_comisiones()[0].pagada is True


def test_rf10_comision_inexistente_es_404(servicio_comisiones):
    with pytest.raises(NoEncontradoError):
        servicio_comisiones.registrar_cheque(999, "CHQ-1", date(2026, 11, 3))


def test_rf10_comision_con_cheque_es_409_estado_invalido(servicio_comisiones, crear_comision, distribuidor, comisiones):
    c = crear_comision(distribuidor)
    servicio_comisiones.registrar_cheque(c.id, "CHQ-1", date(2026, 11, 3))
    with pytest.raises(EstadoInvalidoError):
        servicio_comisiones.registrar_cheque(c.id, "CHQ-2", date(2026, 11, 3))
    assert comisiones.cheques_registrados == [c.id]


@pytest.mark.parametrize(
    ("numero", "fecha", "campo"),
    [
        ("", date(2026, 11, 3), "numero"),
        (None, date(2026, 11, 3), "numero"),
        ("X" * 31, date(2026, 11, 3), "numero"),
        ("CHQ-1", None, "fechaEmision"),
        ("CHQ-1", date(2026, 10, 30), "fechaEmision"),  # anterior al fin del periodo (31 de octubre)
    ],
)
def test_rf10_numero_o_fecha_invalidos_son_422(
    servicio_comisiones, comisiones, crear_comision, distribuidor, numero, fecha, campo
):
    c = crear_comision(distribuidor)
    with pytest.raises(ValidacionError) as e:
        servicio_comisiones.registrar_cheque(c.id, numero, fecha)
    assert e.value.campo == campo and not comisiones.cheques_registrados and c.cheque is None


def test_rf10_un_numero_repetido_lo_rechaza_el_repositorio_como_duplicado(
    servicio_comisiones, comisiones, crear_comision, distribuidor
):
    from chibchaweb.dominio.errores import DuplicadoError

    c = crear_comision(distribuidor)
    comisiones.fallar_con = DuplicadoError("numero", "Ya existe un registro con ese valor de numero")
    with pytest.raises(DuplicadoError) as e:
        servicio_comisiones.registrar_cheque(c.id, "CHQ-1", date(2026, 11, 3))
    assert e.value.campo == "numero"


def test_rf10_la_contingencia_al_registrar_el_cheque_se_propaga(
    servicio_comisiones, comisiones, crear_comision, distribuidor
):
    c = crear_comision(distribuidor)
    comisiones.fallar_con = ContingenciaActivaError("BD caída")
    with pytest.raises(ContingenciaActivaError):
        servicio_comisiones.registrar_cheque(c.id, "CHQ-1", date(2026, 11, 3))
