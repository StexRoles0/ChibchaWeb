"""Pagos, comisiones y cheques: RF-09 (monto = base × porcentaje) y RF-10 (cheque manual).

La categoría y el porcentaje los asigna el trigger RN-11 de la BD, no el dominio."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from chibchaweb.dominio._comun import ZONA
from chibchaweb.dominio.errores import EstadoInvalidoError, ReglaNegocioError, ValidacionError
from chibchaweb.dominio.facturacion import (
    Cheque,
    Comision,
    EstadoPago,
    Pago,
    ResultadoRenovacion,
    mes_a_fecha,
)


def _pago(suscripcion, monto="54.00", dia=15, estado=EstadoPago.EXITOSO, comisionado=False):
    return Pago(
        Decimal(monto),
        estado,
        suscripcion,
        fecha=datetime(2026, 11, dia, 10, 0, tzinfo=ZONA),
        referencia_franquicia="REF-1" if estado is EstadoPago.EXITOSO else None,
        comisionado=comisionado,
    )


@pytest.fixture
def referido(cliente, distribuidor, nueva_suscripcion):
    cliente.asociar_distribuidor(distribuidor)
    distribuidor.agregar_referido(cliente)
    return nueva_suscripcion(cliente, id=1)


@pytest.fixture
def comision(distribuidor):
    return Comision(date(2026, 11, 1), date(2026, 11, 30), 1, "Básico", Decimal("0.10"), distribuidor, id=7)


# --- Pago ------------------------------------------------------------------------------------


def test_pago_estados_y_disponibilidad(referido):
    exitoso = _pago(referido)
    assert exitoso.es_exitoso() and exitoso.esta_disponible_para_comision()
    exitoso.marcar_comisionado()
    assert exitoso.comisionado and not exitoso.esta_disponible_para_comision()
    with pytest.raises(ReglaNegocioError):
        exitoso.marcar_comisionado()
    fallido = _pago(referido, estado=EstadoPago.FALLIDO)
    assert not fallido.es_exitoso() and not fallido.esta_disponible_para_comision()
    assert [e.value for e in EstadoPago] == ["EXITOSO", "FALLIDO"]
    assert "EXITOSO" in repr(exitoso) and exitoso.fecha.day == 15 and exitoso.monto == Decimal("54.00")


def test_pago_validaciones(referido):
    with pytest.raises(ValidacionError):
        Pago(Decimal("0"), EstadoPago.EXITOSO, referido, referencia_franquicia="R")
    with pytest.raises(ValidacionError):
        Pago(Decimal("1"), EstadoPago.EXITOSO, referido)  # sin referencia
    with pytest.raises(ValidacionError):
        Pago(Decimal("1"), EstadoPago.FALLIDO, referido, referencia_franquicia="R")
    with pytest.raises(ValidacionError):
        Pago(Decimal("1"), "EXITOSO", referido, referencia_franquicia="R")  # type: ignore[arg-type]
    with pytest.raises(ValidacionError):
        Pago(Decimal("1"), EstadoPago.EXITOSO, None, referencia_franquicia="R")  # type: ignore[arg-type]
    with pytest.raises(ValidacionError):
        Pago(Decimal("1"), EstadoPago.EXITOSO, referido, referencia_franquicia="R" * 101)


# --- RF-09 comisión ----------------------------------------------------------------------------


def test_rf09_monto_es_suma_de_pagos_por_porcentaje(comision, referido):
    p1, p2 = _pago(referido, "54.00"), _pago(referido, "28.50", dia=20)
    comision.agregar_pago_base(p1)
    comision.agregar_pago_base(p2)
    assert comision.calcular_monto() == Decimal("8.25")  # 82.50 × 0.10
    assert p1.comisionado and p2.comisionado
    assert comision.pagos_base == (p1, p2)


def test_rf09_premium_15_por_ciento(distribuidor, referido):
    c = Comision(date(2026, 11, 1), date(2026, 11, 30), 150, "Premium", Decimal("0.15"), distribuidor)
    c.agregar_pago_base(_pago(referido, "54.00"))
    assert c.calcular_monto() == Decimal("8.10")


def test_rf09_rechaza_pago_fallido_o_ya_comisionado(comision, referido):
    with pytest.raises(ReglaNegocioError):
        comision.agregar_pago_base(_pago(referido, estado=EstadoPago.FALLIDO))
    with pytest.raises(ReglaNegocioError):
        comision.agregar_pago_base(_pago(referido, comisionado=True))


def test_rf09_rechaza_pago_fuera_del_periodo(distribuidor, referido):
    c = Comision(date(2026, 11, 16), date(2026, 11, 30), 1, "Básico", Decimal("0.10"), distribuidor)
    pago = _pago(referido, dia=15)
    with pytest.raises(ReglaNegocioError):
        c.agregar_pago_base(pago)
    assert not pago.comisionado


def test_rf09_rechaza_pago_de_cliente_no_referido(comision, nuevo_cliente, nueva_suscripcion):
    ajeno = nueva_suscripcion(nuevo_cliente(correo="x@y.co", id=50), id=5)
    with pytest.raises(ReglaNegocioError):
        comision.agregar_pago_base(_pago(ajeno))


def test_rf09_comision_sin_pagos_vale_cero(comision):
    assert comision.calcular_monto() == Decimal("0.00")


def test_comision_validaciones_y_getters(distribuidor, comision):
    assert (comision.fecha_inicio, comision.fecha_fin, comision.clientes_referidos) == (
        date(2026, 11, 1),
        date(2026, 11, 30),
        1,
    )
    assert comision.nombre_categoria == "Básico" and comision.porcentaje == Decimal("0.10")
    assert comision.beneficiario is distribuidor and comision.cheque is None and "Básico" in repr(comision)
    args = (1, "Básico", Decimal("0.10"), distribuidor)
    with pytest.raises(ValidacionError):
        Comision(date(2026, 12, 1), date(2026, 11, 1), *args)
    with pytest.raises(ValidacionError):
        Comision(None, date(2026, 11, 1), *args)  # type: ignore[arg-type]
    with pytest.raises(ValidacionError):
        Comision(date(2026, 11, 1), date(2026, 11, 2), -1, "Básico", Decimal("0.10"), distribuidor)
    with pytest.raises(ValidacionError):
        Comision(date(2026, 11, 1), date(2026, 11, 2), 1, "Básico", Decimal("0"), distribuidor)
    with pytest.raises(ValidacionError):
        Comision(date(2026, 11, 1), date(2026, 11, 2), 1, "Básico", Decimal("0.1"), None)  # type: ignore[arg-type]


def test_rf09_la_base_cargada_de_la_bd_reemplaza_a_los_pagos(distribuidor):
    """El listado trae la base sumada por la BD: monto = round(base × porcentaje, 2) con HALF_UP."""
    c = Comision(
        date(2026, 10, 1), date(2026, 10, 31), 2, "BASICO", Decimal("0.10"), distribuidor, id=1, base=Decimal("35.00")
    )
    assert c.base == Decimal("35.00") and c.calcular_monto() == Decimal("3.50") and c.mes == "2026-10"
    redondeo = Comision(
        date(2026, 10, 1), date(2026, 10, 31), 2, "BASICO", Decimal("0.15"), distribuidor, base=Decimal("0.50")
    )
    assert redondeo.calcular_monto() == Decimal("0.08")  # 0.075 sube a 0.08


@pytest.mark.parametrize("texto", ["2026-10", " 2026-10 "])
def test_rf09_mes_a_fecha_devuelve_el_primer_dia(texto):
    assert mes_a_fecha(texto) == date(2026, 10, 1)


@pytest.mark.parametrize("texto", ["", None, "2026-13", "2026-00", "26-10", "2026/10", "2026-10-01", "octubre"])
def test_rf09_mes_a_fecha_rechaza_formatos_invalidos(texto):
    with pytest.raises(ValidacionError) as error:
        mes_a_fecha(texto)
    assert error.value.campo == "mes"


def test_rf08_resultados_de_la_renovacion():
    assert [r.value for r in ResultadoRenovacion] == ["EXITOSO", "FALLIDO", "TARJETA_VENCIDA"]
    assert ResultadoRenovacion("TARJETA_VENCIDA") is ResultadoRenovacion.TARJETA_VENCIDA


# --- RF-10 cheque manual ---------------------------------------------------------------------


@pytest.fixture
def comision_octubre(distribuidor):
    return Comision(
        date(2026, 10, 1), date(2026, 10, 31), 2, "BASICO", Decimal("0.10"), distribuidor, id=2, base=Decimal("35.00")
    )


def test_rf10_emitir_cheque_toma_beneficiario_y_monto_de_la_comision(comision_octubre, distribuidor):
    cheque = comision_octubre.emitir_cheque("CHQ-2026-0200", date(2026, 11, 3))
    assert (cheque.numero, cheque.beneficiario, cheque.monto) == ("CHQ-2026-0200", distribuidor.nombre, Decimal("3.50"))
    assert cheque.fecha_emision == date(2026, 11, 3)
    assert comision_octubre.tiene_cheque() and comision_octubre.cheque is cheque


def test_rf10_la_fecha_de_emision_puede_ser_el_ultimo_dia_del_periodo(comision_octubre):
    assert comision_octubre.emitir_cheque("A-1", date(2026, 10, 31)).fecha_emision == date(2026, 10, 31)


def test_rf10_un_segundo_cheque_es_estado_invalido(comision_octubre):
    comision_octubre.emitir_cheque("CHQ-1", date(2026, 11, 3))
    with pytest.raises(EstadoInvalidoError):
        comision_octubre.emitir_cheque("CHQ-2", date(2026, 11, 3))


@pytest.mark.parametrize("numero", ["", "   ", None, "X" * 31])
def test_rf10_numero_vacio_o_de_mas_de_30_caracteres(comision_octubre, numero):
    with pytest.raises(ValidacionError) as error:
        comision_octubre.emitir_cheque(numero, date(2026, 11, 3))
    assert error.value.campo == "numero" and not comision_octubre.tiene_cheque()


@pytest.mark.parametrize("fecha", [None, date(2026, 10, 30)])
def test_rf10_fecha_ausente_o_anterior_al_fin_del_periodo(comision_octubre, fecha):
    with pytest.raises(ValidacionError) as error:
        comision_octubre.emitir_cheque("CHQ-1", fecha)
    assert error.value.campo == "fechaEmision" and not comision_octubre.tiene_cheque()


def test_rf10_el_numero_de_cheque_es_libre_hasta_30_caracteres(comision_octubre):
    assert comision_octubre.emitir_cheque("cualquier-texto-123", date(2026, 11, 3)).numero == "cualquier-texto-123"
    assert Cheque("X" * 30, "Andes", Decimal("1"), date(2026, 12, 1)).numero == "X" * 30


def test_rf10_asociar_cheque_una_sola_vez(comision, referido):
    comision.agregar_pago_base(_pago(referido, "540.00"))
    cheque = Cheque("CHQ-2026-000007", "Andes Digital SAS (900123456)", Decimal("54.00"), date(2026, 12, 1))
    assert not comision.tiene_cheque()
    comision.asociar_cheque(cheque)
    assert comision.tiene_cheque() and comision.cheque is cheque
    with pytest.raises(EstadoInvalidoError):
        comision.asociar_cheque(cheque)


def test_rf10_cheque_exige_base_y_monto_coincidente(comision, referido):
    cheque = Cheque("CHQ-2026-000007", "Andes", Decimal("54.00"), date(2026, 12, 1))
    with pytest.raises(ReglaNegocioError):
        comision.asociar_cheque(cheque)
    comision.agregar_pago_base(_pago(referido, "100.00"))
    with pytest.raises(ReglaNegocioError):
        comision.asociar_cheque(cheque)


@pytest.mark.parametrize("numero", ["", "   ", "X" * 31])
def test_rf10_numero_de_cheque_obligatorio_y_de_maximo_30(numero):
    with pytest.raises(ValidacionError):
        Cheque(numero, "Andes", Decimal("1"), date(2026, 12, 1))


def test_rf10_cheque_validaciones_y_getters():
    c = Cheque("CHQ-2026-000007", "Andes", Decimal("54"), date(2026, 12, 1), id=3)
    assert (c.numero, c.beneficiario, c.monto, c.fecha_emision) == (
        "CHQ-2026-000007",
        "Andes",
        Decimal("54.00"),
        date(2026, 12, 1),
    )
    assert "CHQ" in repr(c)
    with pytest.raises(ValidacionError):
        Cheque("CHQ-2026-000007", "", Decimal("1"), date(2026, 12, 1))
    with pytest.raises(ValidacionError):
        Cheque("CHQ-2026-000007", "A", Decimal("0"), date(2026, 12, 1))
    with pytest.raises(ValidacionError):
        Cheque("CHQ-2026-000007", "A", Decimal("1"), None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("monto", "letras"),
    [
        ("54.00", "CINCUENTA Y CUATRO DÓLARES CON 00/100"),
        ("1.00", "UN DÓLAR CON 00/100"),
        ("0.50", "CERO DÓLARES CON 50/100"),
        ("21.05", "VEINTIÚN DÓLARES CON 05/100"),
        ("100.00", "CIEN DÓLARES CON 00/100"),
        ("101.00", "CIENTO UN DÓLARES CON 00/100"),
        ("16.99", "DIECISÉIS DÓLARES CON 99/100"),
        ("999.10", "NOVECIENTOS NOVENTA Y NUEVE DÓLARES CON 10/100"),
        ("1000.00", "MIL DÓLARES CON 00/100"),
        ("2531.00", "DOS MIL QUINIENTOS TREINTA Y UN DÓLARES CON 00/100"),
        ("21000.00", "VEINTIÚN MIL DÓLARES CON 00/100"),
        ("1000000.00", "UN MILLÓN DE DÓLARES CON 00/100"),
        ("2000001.00", "DOS MILLONES UN DÓLARES CON 00/100"),
        ("3000000.00", "TRES MILLONES DE DÓLARES CON 00/100"),
    ],
)
def test_rf10_monto_en_letras(monto, letras):
    assert Cheque("CHQ-2026-000001", "A", Decimal(monto), date(2026, 12, 1)).monto_en_letras() == letras
