"""CU-SOP-01, CU-SOP-02, RF-13 (bandeja por nivel), RF-14 y RF-15 (enrutamiento): ServicioSoporte con repositorios en
memoria. El escalamiento lo hace ``pr_escalar_ticket``: aquí solo se comprueba la orquestación."""

from datetime import date, datetime

import pytest

from chibchaweb.dominio.errores import (
    EstadoInvalidoError,
    NoEncontradoError,
    ReglaNegocioError,
    UsuarioInactivoError,
    ValidacionError,
)
from chibchaweb.dominio.soporte import CategoriaTicket, EstadoTicket, Ticket
from chibchaweb.servicio._tiempo import ZONA
from chibchaweb.servicio.dto import ResumenDTO, TipoEntidad


def en(dia: int, hora: int = 10, mes: int = 11) -> datetime:
    return datetime(2026, mes, dia, hora, 0, tzinfo=ZONA)


@pytest.fixture
def ticket(soporte, tickets, cliente_registrado):
    id = soporte.registrar_ticket(cliente_registrado.id, CategoriaTicket.RENDIMIENTO, "El sitio no carga", None)
    return tickets.buscar_por_id(id)


# --- SOP-01 (RN-22) ------------------------------------------------------------------------------
def test_rn22_cliente_registra_ticket_abierto_en_el_nivel_inicial(soporte, tickets, cliente_registrado):
    sitio = cliente_registrado.suscripciones[0].sitio
    id = soporte.registrar_ticket(cliente_registrado.id, CategoriaTicket.CORREO, "No llegan correos", sitio.id)
    t = tickets.buscar_por_id(id)
    assert (t.estado, t.nivel_actual.nombre, t.categoria, t.reportante) == (
        EstadoTicket.ABIERTO,
        "Soporte",
        CategoriaTicket.CORREO,
        cliente_registrado,
    )
    assert t.sitio_afectado is sitio and t.movimientos == ()


def test_rn22_sitio_es_opcional(soporte, tickets, cliente_registrado):
    t = tickets.buscar_por_id(soporte.registrar_ticket(cliente_registrado.id, CategoriaTicket.OTRA, "Duda", None))
    assert t.sitio_afectado is None


def test_rn22_cualquier_empleado_puede_registrar_ticket(soporte, tickets, empleado_gestion, empleado_soporte):
    for e in (empleado_gestion, empleado_soporte):
        t = tickets.buscar_por_id(soporte.registrar_ticket(e.id, CategoriaTicket.OTRA, "Mi equipo falla"))
        assert t.reportante is e and t.nivel_actual.orden == 1


def test_rn22_un_empleado_no_puede_indicar_sitio(soporte, empleado_gestion, cliente_registrado):
    with pytest.raises(ValidacionError) as error:
        soporte.registrar_ticket(
            empleado_gestion.id, CategoriaTicket.OTRA, "x", cliente_registrado.suscripciones[0].sitio.id
        )
    assert error.value.campo == "idSitio"


def test_rn22_el_sitio_debe_ser_del_cliente(soporte, cliente_registrado, cliente_suelto):
    ajeno = cliente_suelto.suscripciones[0].sitio.id
    with pytest.raises(ReglaNegocioError):
        soporte.registrar_ticket(cliente_registrado.id, CategoriaTicket.OTRA, "no es mío", ajeno)


def test_registrar_ticket_con_sitio_inexistente(soporte, cliente_registrado):
    with pytest.raises(ValidacionError) as error:
        soporte.registrar_ticket(cliente_registrado.id, CategoriaTicket.OTRA, "x", 9999)
    assert error.value.campo == "idSitio"


def test_registrar_ticket_valida_descripcion_y_categoria(soporte, tickets, cliente_registrado):
    with pytest.raises(ValidacionError) as descripcion:
        soporte.registrar_ticket(cliente_registrado.id, CategoriaTicket.OTRA, "  ")
    with pytest.raises(ValidacionError) as categoria:
        soporte.registrar_ticket(cliente_registrado.id, "OTRA", "x")  # type: ignore[arg-type]
    assert (descripcion.value.campo, categoria.value.campo) == ("descripcion", "categoria")
    assert tickets.buscar_por_filtro("") == []


def test_registrar_ticket_usuario_inactivo_o_inexistente(soporte, cliente_registrado):
    cliente_registrado.inactivar()
    with pytest.raises(UsuarioInactivoError):
        soporte.registrar_ticket(cliente_registrado.id, CategoriaTicket.OTRA, "x")
    with pytest.raises(NoEncontradoError):
        soporte.registrar_ticket(999, CategoriaTicket.OTRA, "x")


def test_registrar_ticket_un_distribuidor_no_es_autenticable(soporte, distribuidor):
    with pytest.raises(ReglaNegocioError):
        soporte.registrar_ticket(distribuidor.id, CategoriaTicket.OTRA, "x")


def test_mis_tickets_solo_los_del_usuario_recientes_primero(
    soporte, tickets, catalogo, cliente_registrado, cliente_suelto
):
    nivel = catalogo.buscar_nivel_inicial()
    viejo = tickets.insertar(Ticket("viejo", CategoriaTicket.OTRA, cliente_registrado, nivel, fecha_creacion=en(1)))
    nuevo = tickets.insertar(Ticket("nuevo", CategoriaTicket.CORREO, cliente_registrado, nivel, fecha_creacion=en(5)))
    tickets.insertar(Ticket("de otro", CategoriaTicket.OTRA, cliente_suelto, nivel))
    assert soporte.consultar_mis_tickets(cliente_registrado.id) == [
        ResumenDTO(nuevo, "CORREO", "Soporte", "ABIERTO"),
        ResumenDTO(viejo, "OTRA", "Soporte", "ABIERTO"),
    ]
    assert soporte.consultar_mis_tickets(999) == []


# --- SOP-02 (RN-24) ------------------------------------------------------------------------------
def test_rn24_bandeja_une_creados_ese_dia_y_abiertos_sin_repetir(
    soporte, tickets, catalogo, cliente_registrado, empleado_soporte
):
    nivel = catalogo.buscar_nivel_inicial()

    def nuevo(descripcion, dia, hora=10):
        return tickets.insertar(
            Ticket(descripcion, CategoriaTicket.OTRA, cliente_registrado, nivel, fecha_creacion=en(dia, hora))
        )

    resuelto_del_dia = nuevo("resuelto del día", 10, 9)
    abierto_del_dia = nuevo("abierto del día", 10, 15)
    escalado_viejo = nuevo("escalado viejo", 8)
    resuelto_viejo = nuevo("resuelto viejo", 9)
    tickets.buscar_por_id(resuelto_del_dia).resolver(empleado_soporte, "ok")
    tickets.buscar_por_id(resuelto_viejo).resolver(empleado_soporte, "ok")
    tickets.buscar_por_id(escalado_viejo).escalar(
        catalogo.buscar_nivel_siguiente(nivel), empleado_soporte, "pasa a gestión"
    )

    filas = soporte.consultar_tickets_diario(date(2026, 11, 10))

    assert [f.id for f in filas] == [
        abierto_del_dia,
        resuelto_del_dia,
        escalado_viejo,
    ]  # del más reciente al más antiguo
    assert [f.estado for f in filas] == ["ABIERTO", "RESUELTO", "ESCALADO"]
    assert filas[2] == ResumenDTO(escalado_viejo, "OTRA", "Gestión", "ESCALADO")
    assert resuelto_viejo not in [f.id for f in filas]


def test_rn24_un_ticket_abierto_creado_ese_dia_no_se_repite(soporte, tickets, catalogo, cliente_registrado):
    id = tickets.insertar(
        Ticket("x", CategoriaTicket.OTRA, cliente_registrado, catalogo.buscar_nivel_inicial(), fecha_creacion=en(10))
    )
    assert [f.id for f in soporte.consultar_tickets_diario(date(2026, 11, 10))] == [id]


def test_rn24_sin_tickets_la_bandeja_esta_vacia(soporte):
    assert soporte.consultar_tickets_diario(date(2026, 11, 10)) == []


def test_rn24_solo_abiertos_cuando_la_fecha_no_tiene_tickets(soporte, ticket):
    assert [f.id for f in soporte.consultar_tickets_diario(date(2001, 1, 1))] == [ticket.id]


# --- SOP-03 (RN-23) ------------------------------------------------------------------------------
def test_rf14_escalar_llama_al_procedimiento_con_el_ticket_el_empleado_y_el_motivo(
    soporte, tickets, ticket, empleado_soporte
):
    soporte.enrutar_por_nivel_servicio(ticket.id, empleado_soporte.id, True, "  Requiere a gestión ")
    assert tickets.escalamientos == [(ticket.id, empleado_soporte.id, "Requiere a gestión")]
    # el servicio no cambia ni guarda el ticket: el nivel y el estado los mueve el trigger RN-14 de la BD
    t = tickets.buscar_por_id(ticket.id)
    assert (t.estado, t.nivel_actual.nombre, t.movimientos) == (EstadoTicket.ABIERTO, "Soporte", ())


def test_rf14_los_errores_de_la_bd_al_escalar_llegan_como_regla_de_negocio(soporte, tickets, ticket, empleado_soporte):
    tickets.escalar_falla_con = ReglaNegocioError("El ticket 1 ya está en el nivel 3 (Desarrollo), el último nivel")
    with pytest.raises(ReglaNegocioError, match="el último nivel"):
        soporte.enrutar_por_nivel_servicio(ticket.id, empleado_soporte.id, True, "más arriba no hay")
    assert tickets.escalamientos == []


def test_rf14_escalar_un_ticket_resuelto_lo_rechaza_la_bd_no_el_dominio(soporte, tickets, ticket, empleado_soporte):
    soporte.enrutar_por_nivel_servicio(ticket.id, empleado_soporte.id, False, "listo")
    tickets.escalar_falla_con = ReglaNegocioError("El ticket 1 ya está resuelto y no se puede escalar")
    with pytest.raises(ReglaNegocioError, match="ya está resuelto"):
        soporte.enrutar_por_nivel_servicio(ticket.id, empleado_soporte.id, True, "otra vez")


def test_rf15_resolver_deja_el_ticket_resuelto(soporte, tickets, ticket, empleado_soporte):
    soporte.enrutar_por_nivel_servicio(ticket.id, empleado_soporte.id, False, "Se reinició el servidor")
    t = tickets.buscar_por_id(ticket.id)
    assert (t.estado, t.nivel_actual.nombre, t.movimientos[0].resulta_en_resolucion()) == (
        EstadoTicket.RESUELTO,
        "Soporte",
        True,
    )


def test_rf15_resolver_un_ticket_ya_resuelto_es_409(soporte, tickets, ticket, empleado_soporte):
    soporte.enrutar_por_nivel_servicio(ticket.id, empleado_soporte.id, False, "listo")
    with pytest.raises(EstadoInvalidoError):
        soporte.enrutar_por_nivel_servicio(ticket.id, empleado_soporte.id, False, "otra vez")
    assert len(tickets.buscar_por_id(ticket.id).movimientos) == 1


@pytest.mark.parametrize("escalar", [True, False])
def test_rn23_la_observacion_es_obligatoria_422(soporte, tickets, ticket, empleado_soporte, escalar):
    with pytest.raises(ValidacionError) as error:
        soporte.enrutar_por_nivel_servicio(ticket.id, empleado_soporte.id, escalar, "   ")
    assert error.value.campo == "observacion"
    t = tickets.buscar_por_id(ticket.id)
    assert t.estado is EstadoTicket.ABIERTO and t.movimientos == ()


def test_rn23_solo_un_empleado_de_soporte_enruta(soporte, tickets, ticket, empleado_gestion, cliente_registrado):
    with pytest.raises(ReglaNegocioError):
        soporte.enrutar_por_nivel_servicio(ticket.id, empleado_gestion.id, False, "yo no atiendo")
    with pytest.raises(ReglaNegocioError):
        soporte.enrutar_por_nivel_servicio(ticket.id, cliente_registrado.id, False, "soy el cliente")


def test_rn23_ticket_o_empleado_inexistente_es_404(soporte, ticket, empleado_soporte):
    with pytest.raises(NoEncontradoError):
        soporte.enrutar_por_nivel_servicio(999, empleado_soporte.id, True, "x")
    with pytest.raises(NoEncontradoError):
        soporte.enrutar_por_nivel_servicio(ticket.id, 999, True, "x")


def test_rn23_un_empleado_inactivo_no_enruta(soporte, ticket, empleado_soporte):
    empleado_soporte.inactivar()
    with pytest.raises(UsuarioInactivoError):
        soporte.enrutar_por_nivel_servicio(ticket.id, empleado_soporte.id, True, "x")


def test_el_detalle_del_ticket_usa_las_convenciones_del_frontend(soporte, consultas, ticket, empleado_soporte):
    soporte.enrutar_por_nivel_servicio(ticket.id, empleado_soporte.id, False, "resuelto")
    campos = dict(c.split(": ", 1) for c in consultas.consultar_detalle(TipoEntidad.TICKET, ticket.id).campos)
    assert (campos["nivel"], campos["estado"], campos["reportante"]) == ("Soporte", "RESUELTO", "Laura Gómez (cliente)")


# --- RF-13 bandeja por nivel ----------------------------------------------------------------------
def _ticket_en(tickets, catalogo, cliente, orden, estado, fecha, descripcion="x"):
    nivel = next(n for n in catalogo.niveles if n.orden == orden)
    t = Ticket(descripcion, CategoriaTicket.OTRA, cliente, catalogo.buscar_nivel_inicial(), fecha_creacion=fecha)
    t._nivel_actual, t._estado = nivel, estado  # lo que dejaría la BD tras los movimientos
    return tickets.insertar(t)


def test_rf13_la_bandeja_trae_abiertos_y_escalados_del_nivel_del_mas_antiguo_al_mas_reciente(
    soporte, tickets, catalogo, cliente_registrado
):
    reciente = _ticket_en(tickets, catalogo, cliente_registrado, 1, EstadoTicket.ABIERTO, en(20))
    antiguo = _ticket_en(tickets, catalogo, cliente_registrado, 1, EstadoTicket.ABIERTO, en(5))
    medio = _ticket_en(tickets, catalogo, cliente_registrado, 1, EstadoTicket.ESCALADO, en(10))
    _ticket_en(tickets, catalogo, cliente_registrado, 1, EstadoTicket.RESUELTO, en(1))  # resuelto: no aparece
    _ticket_en(tickets, catalogo, cliente_registrado, 2, EstadoTicket.ESCALADO, en(2))  # otro nivel
    assert [f.id for f in soporte.consultar_bandeja(1)] == [antiguo, medio, reciente]
    assert [f.estado for f in soporte.consultar_bandeja("1")] == ["ABIERTO", "ESCALADO", "ABIERTO"]


def test_rf13_cada_nivel_tiene_su_bandeja_con_la_forma_del_resumen(soporte, tickets, catalogo, cliente_registrado):
    en_dos = _ticket_en(tickets, catalogo, cliente_registrado, 2, EstadoTicket.ESCALADO, en(2))
    en_tres = _ticket_en(tickets, catalogo, cliente_registrado, 3, EstadoTicket.ESCALADO, en(3))
    assert soporte.consultar_bandeja(2) == [ResumenDTO(en_dos, "OTRA", "Gestión", "ESCALADO")]
    assert soporte.consultar_bandeja(3) == [ResumenDTO(en_tres, "OTRA", "Desarrollo", "ESCALADO")]
    assert soporte.consultar_bandeja(1) == []


@pytest.mark.parametrize("nivel", [None, "", "0", "4", "tres", "1.5"])
def test_rf13_nivel_ausente_o_invalido_es_422_en_nivel(soporte, nivel):
    with pytest.raises(ValidacionError) as error:
        soporte.consultar_bandeja(nivel)
    assert error.value.campo == "nivel"
