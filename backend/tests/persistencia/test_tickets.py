"""MapeadorTicket: ticket con movimientos, sus consultas, la bandeja por nivel (RF-13) y el escalamiento con
``pr_escalar_ticket`` (RF-14). El trigger RN-14 actualiza el nivel y el estado: el mapeador nunca lo hace."""

from datetime import date, datetime

import pytest
from django.db import connection

from chibchaweb.dominio._comun import ZONA
from chibchaweb.dominio.errores import NoEncontradoError, ReglaNegocioError
from chibchaweb.dominio.soporte import CategoriaTicket, EstadoTicket, MovimientoTicket, Ticket


@pytest.fixture
def nivel_inicial(catalogo):
    return catalogo.buscar_nivel_inicial()


@pytest.fixture
def ticket(tickets, cliente, nivel_inicial):
    t = Ticket("El sitio está lento", CategoriaTicket.RENDIMIENTO, cliente, nivel_inicial)
    tickets.insertar(t)
    return t


def test_ida_y_vuelta_con_sitio_y_movimientos(
    tickets, usuarios, suscripciones, cliente, nueva_suscripcion, catalogo, nivel_inicial, empleado_soporte
):
    s = nueva_suscripcion(cliente)
    suscripciones.insertar(s)
    t = Ticket("No carga el correo", CategoriaTicket.CORREO, cliente, nivel_inicial, sitio_afectado=s.sitio)
    t.escalar(catalogo.buscar_nivel_siguiente(nivel_inicial), empleado_soporte, "Pasa a gestión")
    id = tickets.insertar(t)
    assert t.id == id and t.movimientos[0].id
    leido = tickets.buscar_por_id(id)
    assert leido is not t and leido.reportante.id == cliente.id and leido.sitio_afectado.id == s.sitio.id
    assert leido.sitio_afectado is leido.reportante.suscripciones[0].sitio
    assert (leido.descripcion, leido.categoria, leido.estado) == (
        "No carga el correo",
        CategoriaTicket.CORREO,
        EstadoTicket.ESCALADO,
    )
    assert leido.nivel_actual.nombre == "Gestión" and leido.fecha_creacion == t.fecha_creacion
    (m,) = leido.movimientos
    assert (m.observacion, m.estado_resultante, m.nivel_resultante.nombre) == (
        "Pasa a gestión",
        EstadoTicket.ESCALADO,
        "Gestión",
    )
    assert (
        m.responsable.id == empleado_soporte.id
        and m.responsable.puede_realizar("ATENDER_TICKETS")
        and m.fecha == t.movimientos[0].fecha
    )


def test_actualizar_agrega_movimientos_sin_duplicar(tickets, ticket, catalogo, empleado_soporte, nivel_inicial):
    ticket.escalar(catalogo.buscar_nivel_siguiente(nivel_inicial), empleado_soporte, "uno")
    tickets.actualizar(ticket)
    tickets.actualizar(ticket)
    ticket.resolver(empleado_soporte, "listo")
    tickets.actualizar(ticket)
    leido = tickets.buscar_por_id(ticket.id)
    assert leido.estado is EstadoTicket.RESUELTO and [m.observacion for m in leido.movimientos] == ["uno", "listo"]
    assert leido.ultimo_movimiento().resulta_en_resolucion()


def test_consultas(tickets, ticket, usuarios, nuevo_cliente, nivel_inicial, empleado_soporte):
    otro = nuevo_cliente(correo="otro@correo.co", nombre="Pedro Pérez")
    usuarios.insertar(otro)
    cerrado = Ticket("Dominio mal", CategoriaTicket.DOMINIO, otro, nivel_inicial)
    tickets.insertar(cerrado)
    cerrado.resolver(empleado_soporte, "ok")
    tickets.actualizar(cerrado)
    assert ticket.id in [t.id for t in tickets.buscar_abiertos()] and cerrado.id not in [
        t.id for t in tickets.buscar_abiertos()
    ]
    assert [t.id for t in tickets.buscar_por_reportante(otro.id)] == [cerrado.id]
    assert tickets.buscar_por_reportante(999999) == []
    hoy = ticket.fecha_creacion.date()
    assert {t.id for t in tickets.buscar_creados_el(hoy)} == {ticket.id, cerrado.id}  # la semilla es de 2026-10/11
    assert tickets.buscar_creados_el(date(2020, 1, 1)) == []
    assert [t.id for t in tickets.buscar_por_filtro("lento")] == [ticket.id]
    assert [t.id for t in tickets.buscar_por_filtro("pedro")] == [cerrado.id]
    assert len(tickets.buscar_por_filtro("")) == 8 + 2  # la semilla y los dos de la prueba
    with pytest.raises(NoEncontradoError):
        tickets.buscar_por_id(999999)


def test_buscar_creados_el_respeta_el_dia_de_bogota(tickets, cliente, nivel_inicial):
    tarde = datetime(2026, 11, 16, 23, 30, tzinfo=ZONA)  # 04:30 UTC del día siguiente
    t = Ticket("Tarde", CategoriaTicket.OTRA, cliente, nivel_inicial, fecha_creacion=tarde)
    tickets.insertar(t)
    assert [x.id for x in tickets.buscar_creados_el(date(2026, 11, 16))] == [t.id]
    assert tickets.buscar_creados_el(date(2026, 11, 17)) == []


# --- RF-13 bandeja por nivel (semilla: tickets 1 a 8) -----------------------------------------------
def test_rf13_bandeja_del_nivel_1_va_del_mas_antiguo_al_mas_reciente(tickets):
    assert [t.id for t in tickets.buscar_bandeja(1)] == [2, 4, 6, 7, 8]  # el 5 está resuelto
    fechas = [t.fecha_creacion for t in tickets.buscar_bandeja(1)]
    assert fechas == sorted(fechas)


def test_rf13_bandeja_de_los_niveles_2_y_3_trae_escalados(tickets):
    assert [(t.id, t.estado, t.nivel_actual.nombre) for t in tickets.buscar_bandeja(2)] == [
        (1, EstadoTicket.ESCALADO, "Gestión")
    ]
    assert [(t.id, t.estado, t.nivel_actual.nombre) for t in tickets.buscar_bandeja(3)] == [
        (3, EstadoTicket.ESCALADO, "Desarrollo")
    ]
    assert tickets.buscar_bandeja(4) == []


def test_rf13_un_ticket_nuevo_entra_a_la_bandeja_del_nivel_1_al_final(tickets, ticket):
    assert [t.id for t in tickets.buscar_bandeja(1)][-1] == ticket.id


# --- RF-14 pr_escalar_ticket ------------------------------------------------------------------------
PAOLA = 8  # empleada de Soporte de la semilla


def test_rf14_escalar_mueve_el_ticket_con_un_movimiento_y_el_trigger_actualiza_nivel_y_estado(tickets):
    antes = tickets.buscar_por_id(2)
    assert (antes.estado, antes.nivel_actual.orden, len(antes.movimientos)) == (EstadoTicket.ABIERTO, 1, 1)
    tickets.escalar(2, PAOLA, "  Requiere revisar el servidor de correo ")
    despues = tickets.buscar_por_id(2)
    assert (despues.estado, despues.nivel_actual.nombre) == (EstadoTicket.ESCALADO, "Gestión")
    ultimo = despues.ultimo_movimiento()
    assert (ultimo.observacion, ultimo.estado_resultante, ultimo.nivel_resultante.nombre) == (
        "Requiere revisar el servidor de correo",
        EstadoTicket.ESCALADO,
        "Gestión",
    )
    assert ultimo.responsable.id == PAOLA and len(despues.movimientos) == 2
    assert 2 not in [t.id for t in tickets.buscar_bandeja(1)] and 2 in [t.id for t in tickets.buscar_bandeja(2)]


@pytest.mark.parametrize(
    ("ticket", "empleado", "motivo", "mensaje"),
    [
        (
            3,
            PAOLA,
            "más arriba no hay",
            r"El ticket 3 ya está en el nivel 3 \(Desarrollo\), el último nivel de servicio",
        ),
        (5, PAOLA, "ya estaba resuelto", "El ticket 5 ya está resuelto y no se puede escalar"),
        (2, 7, "yo soy de gestión", r"El empleado 7 no es un empleado activo de soporte \(rol: Gestión\)"),
        (2, 12, "soy un cliente", "El empleado 12 no existe"),
        (999, PAOLA, "no existe", "El ticket 999 no existe"),
        (2, PAOLA, "   ", "Debe indicar el motivo del escalamiento"),
    ],
)
def test_rf14_los_errores_de_la_bd_son_regla_de_negocio_con_su_mensaje(tickets, ticket, empleado, motivo, mensaje):
    with pytest.raises(ReglaNegocioError, match=mensaje):
        tickets.escalar(ticket, empleado, motivo)


def test_rf14_un_escalamiento_fallido_no_deja_movimientos(tickets):
    antes = tickets.buscar_por_id(3)
    with pytest.raises(ReglaNegocioError):
        tickets.escalar(3, PAOLA, "x")
    despues = tickets.buscar_por_id(3)
    assert len(despues.movimientos) == len(antes.movimientos) and despues.nivel_actual.orden == 3


# --- RF-15 resolver y RN-14: el mapeador no hace UPDATE de nivel ni de estado ----------------------
def test_rf15_resolver_inserta_un_movimiento_resuelto_y_el_trigger_cierra_el_ticket(tickets, usuarios):
    t = tickets.buscar_por_id(4)
    paola = usuarios.buscar_por_id(PAOLA)
    t.resolver(paola, "El DNS ya resuelve")
    tickets.actualizar(t)
    leido = tickets.buscar_por_id(4)
    assert leido.estado is EstadoTicket.RESUELTO and leido.nivel_actual.orden == 1
    assert leido.ultimo_movimiento().observacion == "El DNS ya resuelve" and len(leido.movimientos) == 1
    assert 4 not in [x.id for x in tickets.buscar_bandeja(1)]


def test_rn14_actualizar_nunca_hace_update_del_estado_ni_del_nivel(tickets, catalogo):
    t = tickets.buscar_por_id(2)
    t._estado, t._nivel_actual = EstadoTicket.RESUELTO, catalogo.buscar_nivel_siguiente(t.nivel_actual)  # solo memoria
    tickets.actualizar(t)  # sin movimientos nuevos: la BD no debe cambiar
    leido = tickets.buscar_por_id(2)
    assert (leido.estado, leido.nivel_actual.orden) == (EstadoTicket.ABIERTO, 1)


def test_rn13_el_trigger_impide_bajar_el_nivel_de_un_ticket(tickets, usuarios, catalogo):
    t = tickets.buscar_por_id(1)  # en el nivel 2
    paola = usuarios.buscar_por_id(PAOLA)
    t._movimientos.append(
        MovimientoTicket("vuelve al nivel 1", EstadoTicket.ABIERTO, catalogo.buscar_nivel_inicial(), paola)
    )
    with pytest.raises(ReglaNegocioError, match="El ticket 1 está en el nivel 2 .* no puede bajar al nivel 1"):
        tickets.actualizar(t)
    assert tickets.buscar_por_id(1).nivel_actual.orden == 2


def test_rn14_cada_movimiento_de_la_semilla_dejo_al_ticket_en_su_estado():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT count(*) FROM ticket t JOIN LATERAL (SELECT * FROM movimiento_ticket m WHERE m.id_ticket = t.id "
            "ORDER BY m.id DESC LIMIT 1) u ON TRUE WHERE t.estado <> u.estado_resultante "
            "OR t.id_nivel_actual <> u.id_nivel_resultante"
        )
        assert cursor.fetchone()[0] == 0
