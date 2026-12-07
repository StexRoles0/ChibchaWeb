"""MapeadorSuscripcion: agregado con sitio y pagos, y sus consultas."""

from datetime import date
from decimal import Decimal

import pytest
from freezegun import freeze_time

from chibchaweb.dominio.errores import DuplicadoError, NoEncontradoError
from chibchaweb.dominio.facturacion import EstadoPago, Pago
from chibchaweb.dominio.hospedaje import EstadoSuscripcion, Plataforma
from tests.falsos import PasarelaPagoFalsa


@pytest.fixture
def suscripcion(usuarios, suscripciones, cliente, nueva_suscripcion):
    s = nueva_suscripcion(cliente)
    suscripciones.insertar(s)
    return s


def test_ida_y_vuelta_con_sitio_y_pagos(usuarios, suscripciones, cliente, nueva_suscripcion):
    s = nueva_suscripcion(cliente)
    s.agregar_pago(Pago(Decimal("54.00"), EstadoPago.EXITOSO, s, referencia_franquicia="REF-1", comisionado=True))
    s.agregar_pago(Pago(Decimal("54.00"), EstadoPago.FALLIDO, s))
    id = suscripciones.insertar(s)
    assert s.id == id and s.sitio.id and all(p.id for p in s.pagos)
    leida = suscripciones.buscar_por_id(id)
    assert leida is not s and leida.titular.id == cliente.id and leida.titular.medio_pago.numero == "4242424242424242"
    assert (leida.paquete.nombre, leida.plan.nombre) == ("Chibcha-Oro", "Semestral")
    assert (leida.fecha_inicio, leida.fecha_corte) == (s.fecha_inicio, s.fecha_corte)
    assert (leida.estado, leida.intentos_fallidos, leida.fecha_proximo_intento) == (EstadoSuscripcion.ACTIVA, 0, None)
    assert (leida.sitio.subdominio, leida.sitio.plataforma) == ("tiendalaura.chibchaweb.com", Plataforma.UNIX)
    assert leida.monto_del_periodo() == Decimal("54.00")
    assert [(p.monto, p.estado, p.referencia_franquicia, p.comisionado) for p in leida.pagos] == [
        (Decimal("54.00"), EstadoPago.EXITOSO, "REF-1", True),
        (Decimal("54.00"), EstadoPago.FALLIDO, None, False),
    ]
    assert leida.pagos[0].fecha == s.pagos[0].fecha and leida.pagos[0].suscripcion is leida
    assert leida in leida.titular.suscripciones


def test_el_cliente_trae_sus_suscripciones(usuarios, suscripcion, cliente):
    leido = usuarios.buscar_por_id(cliente.id)
    assert [s.id for s in leido.suscripciones] == [suscripcion.id]
    assert leido.suscripciones[0].titular is leido


def test_actualizar_cambia_plan_corte_y_estado(suscripciones, suscripcion, catalogo):
    suscripcion.cambiar_paquete(catalogo.buscar_paquete(3))
    suscripcion.cambiar_plan(catalogo.buscar_plan(4))
    suscripcion.avanzar_corte()
    suscripcion.sitio.subdominio = "otro.chibchaweb.com"
    suscripcion.sitio.plataforma = Plataforma.WINDOWS
    assert suscripciones.actualizar(suscripcion) is True
    leida = suscripciones.buscar_por_id(suscripcion.id)
    assert (leida.paquete.nombre, leida.plan.nombre, leida.fecha_corte) == (
        "Chibcha-Platino",
        "Anual",
        suscripcion.fecha_corte,
    )
    assert (leida.sitio.subdominio, leida.sitio.plataforma) == ("otro.chibchaweb.com", Plataforma.WINDOWS)
    suscripcion.suspender()
    suscripciones.actualizar(suscripcion)
    assert suscripciones.buscar_por_id(suscripcion.id).estado is EstadoSuscripcion.SUSPENDIDA
    suscripcion.cancelar()
    suscripciones.actualizar(suscripcion)
    assert suscripciones.buscar_por_id(suscripcion.id).estado is EstadoSuscripcion.CANCELADA


def test_actualizar_devuelve_false_si_no_existe(suscripciones, suscripcion):
    suscripcion._id = 999999
    assert suscripciones.actualizar(suscripcion) is False


def test_actualizar_escribe_los_pagos_nuevos_una_sola_vez_y_el_corte_con_ellos(suscripciones, suscripcion):
    """El cobro exitoso deja pago, corte y estado juntos con un solo ``actualizar`` (ya no hay ``registrar_pago``)."""
    inicial = suscripcion.fecha_corte
    pago = suscripcion.cobrar(PasarelaPagoFalsa())
    assert pago.id is None
    assert suscripciones.actualizar(suscripcion) is True
    assert pago.id is not None
    assert suscripciones.actualizar(suscripcion) is True  # los pagos ya guardados no se duplican
    leida = suscripciones.buscar_por_id(suscripcion.id)
    assert len(leida.pagos) == 1 and leida.pagos[0].id == pago.id
    assert leida.fecha_corte == suscripcion.fecha_corte != inicial


def test_politica_de_cobro_se_guarda_y_se_recarga(suscripciones, suscripcion, nuevo_cliente, nueva_suscripcion):
    class Rechaza(PasarelaPagoFalsa):
        def cobrar(self, medio, monto):
            return ""

    with freeze_time("2026-11-16 15:00:00"):
        suscripcion.cobrar(Rechaza())
    suscripciones.actualizar(suscripcion)
    leida = suscripciones.buscar_por_id(suscripcion.id)
    assert leida.estado is EstadoSuscripcion.EN_MORA and leida.intentos_fallidos == 1
    assert leida.fecha_proximo_intento == date(2026, 11, 19) and leida.fecha_corte == date(2026, 11, 16)
    assert [p.estado for p in leida.pagos] == [EstadoPago.FALLIDO]
    for dia in ("2026-11-19", "2026-11-22", "2026-11-25"):
        with freeze_time(f"{dia} 15:00:00"):
            leida.cobrar(Rechaza())
        suscripciones.actualizar(leida)
    final = suscripciones.buscar_por_id(suscripcion.id)
    assert (final.estado, final.intentos_fallidos, final.fecha_proximo_intento) == (
        EstadoSuscripcion.SUSPENDIDA,
        4,
        None,
    )
    assert len(final.pagos) == 4


def test_buscar_por_cobrar_cubre_corte_cumplido_y_reintento_programado(suscripciones, suscripcion):
    assert suscripciones.buscar_por_cobrar(date(2026, 11, 15)) == []
    assert [s.id for s in suscripciones.buscar_por_cobrar(date(2026, 11, 16))] == [suscripcion.id]
    # En mora: manda la fecha del reintento, no la del corte.
    suscripcion._estado = EstadoSuscripcion.EN_MORA
    suscripcion._intentos_fallidos = 1
    suscripcion._fecha_proximo_intento = date(2026, 11, 19)
    suscripciones.actualizar(suscripcion)
    assert suscripciones.buscar_por_cobrar(date(2026, 11, 18)) == []
    assert [s.id for s in suscripciones.buscar_por_cobrar(date(2026, 11, 19))] == [suscripcion.id]
    for estado in (EstadoSuscripcion.SUSPENDIDA, EstadoSuscripcion.CANCELADA):
        suscripcion._estado = estado
        suscripcion._fecha_proximo_intento = None
        suscripciones.actualizar(suscripcion)
        assert suscripciones.buscar_por_cobrar(date(2030, 1, 1)) == []


def test_buscar_por_filtro_y_sitio(suscripciones, suscripcion):
    assert [s.id for s in suscripciones.buscar_por_filtro("tiendalaura")] == [suscripcion.id]
    assert [s.id for s in suscripciones.buscar_por_filtro("laura gómez")] == [suscripcion.id]
    assert suscripciones.buscar_por_filtro("zzz") == []
    assert len(suscripciones.buscar_por_filtro("")) == 1
    assert suscripciones.buscar_sitio(suscripcion.sitio.id).subdominio == "tiendalaura.chibchaweb.com"
    with pytest.raises(NoEncontradoError):
        suscripciones.buscar_sitio(999999)
    with pytest.raises(NoEncontradoError):
        suscripciones.buscar_por_id(999999)


def test_subdominio_duplicado(suscripciones, suscripcion, cliente, nueva_suscripcion):
    with pytest.raises(DuplicadoError) as e:
        suscripciones.insertar(nueva_suscripcion(cliente))
    assert e.value.campo == "sitio"
