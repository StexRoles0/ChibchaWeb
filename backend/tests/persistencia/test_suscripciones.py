"""MapeadorSuscripcion: agregado con sitio y pagos, sus consultas y los procedimientos de la BD de RF-07 y RF-08."""

from datetime import date, datetime
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from chibchaweb.dominio._comun import ZONA
from chibchaweb.dominio.errores import DuplicadoError, NoEncontradoError, ReglaNegocioError
from chibchaweb.dominio.facturacion import EstadoPago, Pago, ResultadoRenovacion
from chibchaweb.dominio.hospedaje import Plataforma
from tests.falsos import PasarelaPagoFalsa


@pytest.fixture
def suscripcion(usuarios, suscripciones, cliente, nueva_suscripcion):
    s = nueva_suscripcion(cliente)
    suscripciones.insertar(s)
    return s


def test_ida_y_vuelta_con_sitio_y_pagos(usuarios, suscripciones, cliente, nueva_suscripcion):
    s = nueva_suscripcion(cliente)
    s.sitio.asignar_dominio_propio("tiendalaura.co")
    s.agregar_pago(Pago(Decimal("54.00"), EstadoPago.EXITOSO, s, referencia_franquicia="REF-1", comisionado=True))
    s.agregar_pago(Pago(Decimal("54.00"), EstadoPago.FALLIDO, s))
    id = suscripciones.insertar(s)
    assert s.id == id and s.sitio.id and all(p.id for p in s.pagos)
    leida = suscripciones.buscar_por_id(id)
    assert leida is not s and leida.titular.id == cliente.id and leida.titular.medio_pago.numero == "4242424242424242"
    assert (leida.paquete.nombre, leida.plan.nombre) == ("Chibcha-Oro", "Semestral")
    assert (leida.fecha_inicio, leida.fecha_corte, leida.activa) == (s.fecha_inicio, s.fecha_corte, True)
    assert (leida.sitio.subdominio, leida.sitio.dominio_propio, leida.sitio.plataforma) == (
        "tiendalaura.chibchaweb.co",
        "tiendalaura.co",
        Plataforma.UNIX,
    )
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
    suscripcion.sitio.subdominio = "otro.chibchaweb.co"
    suscripcion.sitio.plataforma = Plataforma.WINDOWS
    suscripciones.actualizar(suscripcion)
    leida = suscripciones.buscar_por_id(suscripcion.id)
    assert (leida.paquete.nombre, leida.plan.nombre, leida.fecha_corte) == (
        "Chibcha-Platino",
        "Anual",
        suscripcion.fecha_corte,
    )
    assert (leida.sitio.subdominio, leida.sitio.plataforma) == ("otro.chibchaweb.co", Plataforma.WINDOWS)
    suscripcion.suspender()
    suscripciones.actualizar(suscripcion)
    assert suscripciones.buscar_por_id(suscripcion.id).activa is False


def test_registrar_pago_es_idempotente_y_actualizar_no_duplica(suscripciones, suscripcion):
    pago = suscripcion.cobrar(PasarelaPagoFalsa())
    suscripciones.registrar_pago(pago)
    suscripciones.registrar_pago(pago)  # ya tiene id: no se vuelve a insertar
    suscripciones.actualizar(suscripcion)  # actualizar no toca los pagos
    leida = suscripciones.buscar_por_id(suscripcion.id)
    assert len(leida.pagos) == 1 and leida.pagos[0].id == pago.id and leida.fecha_corte == suscripcion.fecha_corte


def test_d30_registrar_un_pago_exitoso_deja_pago_y_corte_juntos_y_uno_fallido_no_mueve_el_corte(
    suscripciones, suscripcion
):
    inicial = suscripcion.fecha_corte
    fallido = Pago(Decimal("54.00"), EstadoPago.FALLIDO, suscripcion)
    suscripcion.agregar_pago(fallido)
    suscripciones.registrar_pago(fallido)
    assert suscripciones.buscar_por_id(suscripcion.id).fecha_corte == inicial

    pago = suscripcion.cobrar(PasarelaPagoFalsa())  # exitoso: avanza el corte en memoria
    suscripciones.registrar_pago(pago)  # sin llamar a actualizar: el corte viaja con el pago
    leida = suscripciones.buscar_por_id(suscripcion.id)
    assert leida.fecha_corte == suscripcion.fecha_corte != inicial and len(leida.pagos) == 2


def test_buscar_vencidas(suscripciones, suscripcion):
    """Semilla: 8 activas vencen entre el 3 y el 20 de noviembre de 2026; la 10 está inactiva."""
    sin_la_nueva = {s.id for s in suscripciones.buscar_vencidas(date(2026, 11, 2))} - {suscripcion.id}
    assert sin_la_nueva == set()  # a la fecha de referencia de los datos aún no vence ninguna
    assert [s.id for s in suscripciones.buscar_vencidas(date(2026, 11, 3))] == [9]  # corta el 3 de noviembre
    assert {s.id for s in suscripciones.buscar_vencidas(date(2026, 11, 20))} - {suscripcion.id} == {9, 3, 1, 5, 2, 8, 4}
    assert 10 not in {s.id for s in suscripciones.buscar_vencidas(date(2030, 1, 1))}  # inactiva
    assert suscripcion.id in {s.id for s in suscripciones.buscar_vencidas(date(2026, 11, 16))}
    suscripcion.suspender()
    suscripciones.actualizar(suscripcion)
    assert suscripcion.id not in {s.id for s in suscripciones.buscar_vencidas(date(2030, 1, 1))}


def test_buscar_por_filtro_y_sitio(suscripciones, suscripcion):
    assert [s.id for s in suscripciones.buscar_por_filtro("tiendalaura")] == [suscripcion.id]
    assert [s.id for s in suscripciones.buscar_por_filtro("laura gómez")] == [suscripcion.id]
    assert suscripciones.buscar_por_filtro("zzz") == []
    assert len(suscripciones.buscar_por_filtro("")) == 10 + 1  # la semilla y la nueva
    assert suscripciones.buscar_sitio(suscripcion.sitio.id).subdominio == "tiendalaura.chibchaweb.co"
    with pytest.raises(NoEncontradoError):
        suscripciones.buscar_sitio(999999)
    with pytest.raises(NoEncontradoError):
        suscripciones.buscar_por_id(999999)


def test_subdominio_duplicado(suscripciones, suscripcion, cliente, nueva_suscripcion):
    with pytest.raises(DuplicadoError) as e:
        suscripciones.insertar(nueva_suscripcion(cliente))
    assert e.value.campo == "sitio"


def test_pagos_para_comision_filtra_por_distribuidor_periodo_y_estado(
    usuarios, suscripciones, nuevo_cliente, distribuidor, nueva_suscripcion
):
    referido = nuevo_cliente(correo="ref@correo.co")
    referido.asociar_distribuidor(distribuidor)
    usuarios.insertar(referido)
    libre = nuevo_cliente(correo="libre@correo.co")
    usuarios.insertar(libre)
    s1, s2 = nueva_suscripcion(referido, "uno"), nueva_suscripcion(libre, "dos")
    ahora = datetime(2026, 12, 15, 12, 0, tzinfo=ZONA)
    fuera = datetime(2027, 2, 1, 12, 0, tzinfo=ZONA)
    s1.agregar_pago(Pago(Decimal("10.00"), EstadoPago.EXITOSO, s1, fecha=ahora, referencia_franquicia="A"))
    s1.agregar_pago(Pago(Decimal("11.00"), EstadoPago.EXITOSO, s1, fecha=fuera, referencia_franquicia="B"))
    s1.agregar_pago(Pago(Decimal("12.00"), EstadoPago.FALLIDO, s1, fecha=ahora))
    s1.agregar_pago(
        Pago(Decimal("13.00"), EstadoPago.EXITOSO, s1, fecha=ahora, referencia_franquicia="C", comisionado=True)
    )
    s2.agregar_pago(Pago(Decimal("14.00"), EstadoPago.EXITOSO, s2, fecha=ahora, referencia_franquicia="D"))
    suscripciones.insertar(s1)
    suscripciones.insertar(s2)
    pagos = suscripciones.buscar_pagos_para_comision(distribuidor, date(2026, 12, 1), date(2026, 12, 31))
    assert [p.monto for p in pagos] == [Decimal("10.00")]
    assert pagos[0].suscripcion.titular.distribuidor is distribuidor and pagos[0].esta_disponible_para_comision()
    # el último día del periodo cuenta completo
    assert len(suscripciones.buscar_pagos_para_comision(distribuidor, date(2026, 12, 15), date(2026, 12, 15))) == 1


# --- RF-07 pr_contratar_hosting -------------------------------------------------------------------
def _contratacion(suscripciones, cliente=12, sitio="Nuevo-Sitio.chibchaweb.co", plataforma="unix", paquete=2, plan=3,
                  referencia="REF-OK"):  # fmt: skip
    suscripciones.contratar_hosting(cliente, sitio, plataforma, paquete, plan, referencia)


def test_rf07_contratar_hosting_crea_sitio_suscripcion_y_primer_pago(suscripciones):
    _contratacion(suscripciones)
    (nueva,) = suscripciones.buscar_por_filtro("nuevo-sitio")
    assert nueva.sitio.subdominio == "nuevo-sitio.chibchaweb.co" and nueva.sitio.plataforma is Plataforma.UNIX
    assert (nueva.titular.id, nueva.paquete.nombre, nueva.plan.nombre, nueva.activa) == (
        12,
        "Chibcha-Oro",
        "Semestral",
        True,
    )
    (hoy,) = _una("SELECT current_date")
    assert nueva.fecha_inicio == hoy and nueva.fecha_corte > hoy  # corte = hoy + meses del plan
    (pago,) = nueva.pagos
    assert (pago.monto, pago.estado, pago.referencia_franquicia) == (Decimal("54.00"), EstadoPago.EXITOSO, "REF-OK")


def _una(sql, params=None):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"sitio": "laespiga.chibchaweb.co"}, "El subdominio laespiga.chibchaweb.co ya está registrado"),
        ({"sitio": "LAESPIGA.chibchaweb.co"}, "ya está registrado"),
        ({"referencia": None}, "La franquicia rechazó el cobro de 54.00 USD a la tarjeta terminada en 1111"),
        ({"cliente": 14}, "La tarjeta terminada en 5904 del cliente 14 venció el 2026-10-31"),
        ({"cliente": 999}, "El cliente 999 no existe"),
        ({"paquete": 99}, "El paquete 99 no existe"),
        ({"plan": 99}, "El plan de pago 99 no existe"),
        ({"plataforma": "MAC"}, "La plataforma MAC no es válida"),
        ({"sitio": " "}, "Debe indicar el subdominio del sitio"),
    ],
)
def test_rf07_las_reglas_de_la_bd_llegan_como_regla_de_negocio_con_su_mensaje(suscripciones, cambios, mensaje):
    antes = _una("SELECT count(*) FROM suscripcion")
    with pytest.raises(ReglaNegocioError, match=mensaje):
        _contratacion(suscripciones, **cambios)
    assert _una("SELECT count(*) FROM suscripcion") == antes and _una("SELECT count(*) FROM sitio_web") == (10,)


def test_rf07_un_cliente_inactivo_no_contrata(usuarios, suscripciones):
    usuarios.inactivar(12)
    with pytest.raises(ReglaNegocioError, match="El cliente 12 está inactivo y no puede contratar"):
        _contratacion(suscripciones)


def test_rf07_un_error_de_la_bd_dentro_de_la_transaccion_no_la_rompe(suscripciones):
    """El CALL corre en su propio savepoint: tras el error se puede seguir usando la conexión."""
    with pytest.raises(ReglaNegocioError):
        _contratacion(suscripciones, referencia=None)
    _contratacion(suscripciones)
    assert len(suscripciones.buscar_por_filtro("nuevo-sitio")) == 1


# --- RF-08 pr_registrar_renovacion ----------------------------------------------------------------
def test_rf08_buscar_vencidas_consulta_la_vista(suscripciones):
    """La tarea de RF-08 se apoya en v_suscripciones_por_vencer (T05), no en un filtro ORM."""
    with CaptureQueriesContext(connection) as consultas:
        ids = [s.id for s in suscripciones.buscar_vencidas(date(2026, 11, 20))]
    assert ids == [1, 2, 3, 4, 5, 8, 9]
    assert any("v_suscripciones_por_vencer" in c["sql"] for c in consultas.captured_queries)


def test_rf08_renovacion_exitosa_registra_el_pago_y_avanza_el_corte(suscripciones):
    antes = suscripciones.buscar_por_id(9)  # Plata mensual, corta el 2026-11-03
    resultado = suscripciones.registrar_renovacion(9, "REF-RENOV", date(2026, 11, 3))
    assert resultado is ResultadoRenovacion.EXITOSO
    despues = suscripciones.buscar_por_id(9)
    assert despues.fecha_corte == date(2026, 12, 3) and despues.activa and antes.fecha_corte == date(2026, 11, 3)
    nuevo = despues.pagos[-1]
    assert (nuevo.monto, nuevo.estado, nuevo.referencia_franquicia) == (
        Decimal("5.00"),
        EstadoPago.EXITOSO,
        "REF-RENOV",
    )
    assert len(despues.pagos) == len(antes.pagos) + 1


def test_rf08_cobro_rechazado_deja_un_pago_fallido_y_la_suscripcion_inactiva(suscripciones):
    assert suscripciones.registrar_renovacion(9, None, date(2026, 11, 3)) is ResultadoRenovacion.FALLIDO
    despues = suscripciones.buscar_por_id(9)
    assert despues.activa is False and despues.fecha_corte == date(2026, 11, 3)
    assert (despues.pagos[-1].estado, despues.pagos[-1].referencia_franquicia) == (EstadoPago.FALLIDO, None)


def test_rf08_tarjeta_vencida_no_registra_pago_y_deja_la_suscripcion_inactiva(suscripciones):
    antes = len(suscripciones.buscar_por_id(3).pagos)  # cliente 14: tarjeta vencida el 2026-10-31
    assert suscripciones.registrar_renovacion(3, None, date(2026, 11, 5)) is ResultadoRenovacion.TARJETA_VENCIDA
    despues = suscripciones.buscar_por_id(3)
    assert despues.activa is False and len(despues.pagos) == antes


@pytest.mark.parametrize(
    ("suscripcion", "fecha", "mensaje"),
    [
        (999, date(2026, 11, 28), "La suscripción 999 no existe"),
        (10, date(2026, 11, 28), "La suscripción 10 está inactiva y no se renueva"),
        (4, date(2026, 11, 5), "La suscripción 4 vence el 2026-11-20: aún no corresponde renovarla"),
    ],
)
def test_rf08_los_errores_de_la_bd_son_regla_de_negocio(suscripciones, suscripcion, fecha, mensaje):
    with pytest.raises(ReglaNegocioError, match=mensaje):
        suscripciones.registrar_renovacion(suscripcion, "REF", fecha)


def test_rf08_un_error_de_una_suscripcion_no_deshace_las_demas(suscripciones):
    """Cada llamada va en su propio savepoint: la renovación 9 queda aunque la 10 falle."""
    suscripciones.registrar_renovacion(9, "REF-A", date(2026, 11, 3))
    with pytest.raises(ReglaNegocioError):
        suscripciones.registrar_renovacion(10, "REF-B", date(2026, 11, 3))
    assert suscripciones.buscar_por_id(9).fecha_corte == date(2026, 12, 3)


def test_rn12_el_trigger_impide_un_pago_con_la_tarjeta_vencida_y_se_traduce(suscripciones):
    """Registrar un pago a mano de la suscripción 3 (tarjeta vencida el 2026-10-31) en una fecha posterior."""
    s = suscripciones.buscar_por_id(3)
    pago = Pago(
        Decimal("5.00"),
        EstadoPago.EXITOSO,
        s,
        fecha=datetime(2026, 11, 5, 10, 0, tzinfo=ZONA),
        referencia_franquicia="REF-X",
    )
    s.agregar_pago(pago)
    with pytest.raises(ReglaNegocioError, match="No se puede registrar el pago del 2026-11-05"):
        suscripciones.registrar_pago(pago)
