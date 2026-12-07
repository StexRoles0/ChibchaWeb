"""Soporte: RN-29 y RN-30 (RN-31 vive en el servicio; se comprueba el apoyo del dominio)."""

from datetime import datetime

import pytest
from freezegun import freeze_time

from chibchaweb.dominio._comun import ZONA
from chibchaweb.dominio.errores import NoEncontradoError, ReglaNegocioError, ValidacionError
from chibchaweb.dominio.soporte import CategoriaTicket, EstadoTicket, MovimientoTicket, NivelServicio, Ticket


@pytest.fixture
def niveles(catalogo):
    return catalogo.niveles


@pytest.fixture
def ticket(cliente, niveles):
    return Ticket("El sitio está caído", CategoriaTicket.RENDIMIENTO, cliente, niveles[0])


# --- Niveles -----------------------------------------------------------------------------------


def test_niveles_ordenados(niveles):
    soporte, gestion, desarrollo = niveles
    assert soporte.puede_escalar() and gestion.puede_escalar() and not desarrollo.puede_escalar()
    assert soporte.precede(gestion) and not desarrollo.precede(soporte)
    assert (desarrollo.nombre, desarrollo.orden, desarrollo.es_ultimo) == ("Desarrollo", 3, True)
    assert "Desarrollo" in repr(desarrollo)
    with pytest.raises(ValidacionError):
        NivelServicio("X", 0, False)


# --- RN-29 registro ----------------------------------------------------------------------------


def test_rn29_ticket_nuevo_abierto_en_nivel_inicial(ticket, cliente, niveles):
    assert ticket.estado is EstadoTicket.ABIERTO and ticket.nivel_actual is niveles[0]
    assert ticket.esta_abierto() and ticket.reportante is cliente and ticket.movimientos == ()
    assert ticket.categoria is CategoriaTicket.RENDIMIENTO and ticket.descripcion == "El sitio está caído"
    assert ticket.sitio_afectado is None and "ABIERTO" in repr(ticket)


def test_rn29_ticket_nuevo_no_puede_empezar_en_otro_nivel_o_estado(cliente, niveles):
    with pytest.raises(ReglaNegocioError):
        Ticket("x", CategoriaTicket.OTRA, cliente, niveles[1])
    with pytest.raises(ReglaNegocioError):
        Ticket("x", CategoriaTicket.OTRA, cliente, niveles[0], estado=EstadoTicket.ESCALADO)


def test_rn29_empleado_tambien_registra(empleado_soporte, niveles):
    t = Ticket("Correo lento", CategoriaTicket.CORREO, empleado_soporte, niveles[0])
    assert t.reportante is empleado_soporte


def test_rn29_distribuidor_o_inactivo_no_registra(distribuidor, cliente, niveles):
    with pytest.raises(ReglaNegocioError):
        Ticket("x", CategoriaTicket.OTRA, distribuidor, niveles[0])
    cliente.inactivar()
    with pytest.raises(ReglaNegocioError):
        Ticket("x", CategoriaTicket.OTRA, cliente, niveles[0])


def test_rn29_sitio_afectado_debe_ser_del_cliente(cliente, nuevo_cliente, nueva_suscripcion, niveles):
    propia = nueva_suscripcion(cliente, sitio="propio", id=1)
    t = Ticket("x", CategoriaTicket.DOMINIO, cliente, niveles[0], sitio_afectado=propia.sitio)
    assert t.sitio_afectado is propia.sitio
    ajena = nueva_suscripcion(nuevo_cliente(correo="o@x.co", id=99), sitio="ajeno", id=2)
    with pytest.raises(ReglaNegocioError):
        Ticket("x", CategoriaTicket.DOMINIO, cliente, niveles[0], sitio_afectado=ajena.sitio)


def test_rn29_validaciones_basicas(cliente, niveles):
    with pytest.raises(ValidacionError):
        Ticket("   ", CategoriaTicket.OTRA, cliente, niveles[0])
    with pytest.raises(ValidacionError):
        Ticket("x", "OTRA", cliente, niveles[0])  # type: ignore[arg-type]
    with pytest.raises(ValidacionError):
        Ticket("x", CategoriaTicket.OTRA, cliente, niveles[0], estado="ABIERTO")  # type: ignore[arg-type]
    with pytest.raises(ValidacionError):
        Ticket("x", CategoriaTicket.OTRA, None, niveles[0])  # type: ignore[arg-type]
    assert [c.value for c in CategoriaTicket] == ["RENDIMIENTO", "CORREO", "BASE_DATOS", "DOMINIO", "OTRA"]


def test_ticket_reconstruido_no_revalida_reglas_de_alta(cliente, niveles):
    t = Ticket("x", CategoriaTicket.OTRA, cliente, niveles[2], id=5, estado=EstadoTicket.ESCALADO)
    assert t.id == 5 and t.nivel_actual is niveles[2]


# --- RN-30 enrutamiento ------------------------------------------------------------------------


def test_rn30_escalar_pasa_al_siguiente_nivel_y_registra_movimiento(ticket, niveles, empleado_soporte):
    assert ticket.escalar(niveles[1], empleado_soporte, "Requiere revisión de gestión") is True
    assert ticket.estado is EstadoTicket.ESCALADO and ticket.nivel_actual is niveles[1]
    mov = ticket.ultimo_movimiento()
    assert isinstance(mov, MovimientoTicket)
    assert (mov.estado_resultante, mov.nivel_resultante, mov.responsable, mov.observacion) == (
        EstadoTicket.ESCALADO,
        niveles[1],
        empleado_soporte,
        "Requiere revisión de gestión",
    )
    assert not mov.resulta_en_resolucion() and "ESCALADO" in repr(mov)


def test_rn30_escalar_devuelve_false_en_el_ultimo_nivel(ticket, niveles, empleado_soporte):
    assert ticket.escalar(niveles[1], empleado_soporte, "a") is True
    assert ticket.escalar(niveles[2], empleado_soporte, "b") is True
    assert ticket.escalar(niveles[2], empleado_soporte, "c") is False
    assert ticket.nivel_actual is niveles[2] and len(ticket.movimientos) == 2


def test_rn30_escalar_solo_al_nivel_inmediatamente_siguiente(ticket, niveles, empleado_soporte):
    assert ticket.escalar(niveles[2], empleado_soporte, "salto") is False  # no se salta el nivel 2
    assert ticket.nivel_actual is niveles[0] and ticket.movimientos == ()


def test_rn30_escalar_hacia_un_nivel_no_posterior_devuelve_false(ticket, niveles, empleado_soporte):
    assert ticket.escalar(niveles[0], empleado_soporte, "a") is False
    assert ticket.escalar(None, empleado_soporte, "a") is False  # type: ignore[arg-type]
    assert ticket.estado is EstadoTicket.ABIERTO


def test_rn30_resolver_y_ya_no_admite_cambios(ticket, niveles, empleado_soporte):
    assert ticket.resolver(empleado_soporte, "Se reinició el servidor") is True
    assert ticket.estado is EstadoTicket.RESUELTO and not ticket.esta_abierto()
    assert ticket.ultimo_movimiento().resulta_en_resolucion()
    assert ticket.ultimo_movimiento().nivel_resultante is niveles[0]
    assert ticket.escalar(niveles[1], empleado_soporte, "x") is False
    assert ticket.resolver(empleado_soporte, "x") is False
    assert len(ticket.movimientos) == 1


def test_rn30_observacion_obligatoria(ticket, empleado_soporte):
    assert ticket.resolver(empleado_soporte, "  ") is False
    assert ticket.estado is EstadoTicket.ABIERTO and ticket.movimientos == ()


def test_rn30_solo_soporte_enruta(ticket, nuevo_empleado, niveles):
    gestion = nuevo_empleado(rol_id=1, correo="gestion@chibchaweb.co", id=21)
    assert ticket.resolver(gestion, "x") is False
    assert ticket.escalar(niveles[1], gestion, "x") is False
    assert ticket.estado is EstadoTicket.ABIERTO


def test_registrar_movimiento_devuelve_false_si_esta_resuelto(ticket, niveles, empleado_soporte):
    movimiento = MovimientoTicket("manual", EstadoTicket.ESCALADO, niveles[1], empleado_soporte)
    assert ticket.registrar_movimiento(movimiento) is True
    assert ticket.historial() == (movimiento,)
    ticket.resolver(empleado_soporte, "listo")
    assert (
        ticket.registrar_movimiento(MovimientoTicket("tarde", EstadoTicket.ESCALADO, niveles[1], empleado_soporte))
        is False
    )
    assert len(ticket.historial()) == 2


def test_historial_en_orden_cronologico_y_ultimo_movimiento(ticket, niveles, empleado_soporte):
    with pytest.raises(NoEncontradoError):
        ticket.ultimo_movimiento()
    assert ticket.historial() == ()
    with freeze_time("2026-11-16 15:00:00"):
        ticket.escalar(niveles[1], empleado_soporte, "primero")
        ticket.resolver(empleado_soporte, "segundo")  # misma hora: gana el último agregado
    assert [m.observacion for m in ticket.historial()] == ["primero", "segundo"]
    assert ticket.ultimo_movimiento().observacion == "segundo"
    assert len(ticket.movimientos) == 2
    assert ticket.ultimo_movimiento().fecha == datetime(2026, 11, 16, 10, 0, tzinfo=ZONA)


def test_historial_ordena_por_fecha_aunque_se_hayan_registrado_en_otro_orden(ticket, niveles, empleado_soporte):
    tarde = MovimientoTicket(
        "tarde", EstadoTicket.ESCALADO, niveles[1], empleado_soporte, fecha=datetime(2026, 11, 17, 8, tzinfo=ZONA)
    )
    temprano = MovimientoTicket(
        "temprano", EstadoTicket.ESCALADO, niveles[1], empleado_soporte, fecha=datetime(2026, 11, 16, 8, tzinfo=ZONA)
    )
    ticket.registrar_movimiento(tarde)
    ticket.registrar_movimiento(temprano)
    assert ticket.historial() == (temprano, tarde)
    assert ticket.ultimo_movimiento() is tarde


def test_movimiento_validaciones(niveles, empleado_soporte):
    with pytest.raises(ValidacionError):
        MovimientoTicket("x", "RESUELTO", niveles[0], empleado_soporte)  # type: ignore[arg-type]
    with pytest.raises(ValidacionError):
        MovimientoTicket("x", EstadoTicket.RESUELTO, niveles[0], None)  # type: ignore[arg-type]


# --- RN-31 (servicio): el dominio aporta esta_abierto y fecha_creacion --------------------------


def test_rn31_apoyo_del_dominio_para_la_bandeja(cliente, niveles, empleado_soporte):
    with freeze_time("2026-11-15 15:00:00"):
        viejo = Ticket("viejo", CategoriaTicket.OTRA, cliente, niveles[0])
    with freeze_time("2026-11-16 15:00:00"):
        nuevo = Ticket("nuevo", CategoriaTicket.OTRA, cliente, niveles[0])
    assert nuevo.resolver(empleado_soporte, "ok")
    assert viejo.esta_abierto() and not nuevo.esta_abierto()
    assert nuevo.fecha_creacion > viejo.fecha_creacion
