"""MapeadorSolicitudDominio."""

import pytest
from django.db import connection

from chibchaweb.dominio.dominios_web import ConstructorXML, EstadoSolicitud, SolicitudDominio
from chibchaweb.dominio.errores import NoEncontradoError
from tests.falsos import RegistradorDominioFalso


def test_ida_y_vuelta_y_cambio_de_estado(solicitudes, cliente):
    s = SolicitudDominio("TiendaLaura", "co", cliente)
    id = solicitudes.insertar(s)
    assert s.id == id
    leida = solicitudes.buscar_por_id(id)
    assert leida is not s and leida.solicitante.id == cliente.id and leida.solicitante.correo == cliente.correo
    assert (leida.nombre, leida.extension, leida.estado) == ("tiendalaura", ".co", EstadoSolicitud.REGISTRADA)
    assert leida.fecha_solicitud == s.fecha_solicitud and leida.fecha_envio is None and leida.requiere_envio()
    # D-19: se registra en REGISTRADA y el envío actualiza el estado.
    assert s.enviar(RegistradorDominioFalso(), s.generar_documento(ConstructorXML())) is True
    assert solicitudes.actualizar(s) is True
    enviada = solicitudes.buscar_por_id(id)
    assert enviada.estado is EstadoSolicitud.ENVIADA and enviada.fecha_envio == s.fecha_envio


def test_un_envio_fallido_queda_pendiente_de_reenvio_y_luego_se_reenvia(solicitudes, cliente):
    s = SolicitudDominio("caida", ".co", cliente)
    solicitudes.insertar(s)
    assert s.enviar(RegistradorDominioFalso(), s.generar_documento(ConstructorXML())) is False
    solicitudes.actualizar(s)
    pendiente = solicitudes.buscar_por_id(s.id)
    assert pendiente.estado is EstadoSolicitud.PENDIENTE_REENVIO and pendiente.fecha_envio is None
    assert pendiente.requiere_envio()
    with connection.cursor() as c:
        c.execute("SELECT estado FROM solicitud_dominio WHERE id=%s", [s.id])
        assert c.fetchone()[0] == "PENDIENTE_REENVIO"
    assert pendiente.enviar(RegistradorDominioFalso(), "<xml/>") is True
    solicitudes.actualizar(pendiente)
    assert solicitudes.buscar_por_id(s.id).estado is EstadoSolicitud.ENVIADA


def test_actualizar_devuelve_false_si_no_existe(solicitudes, cliente):
    assert solicitudes.actualizar(SolicitudDominio("x", ".co", cliente, id=999999)) is False


def test_consultas(solicitudes, cliente, nuevo_cliente, usuarios):
    otro = nuevo_cliente(correo="otro@correo.co", nombre="Pedro Pérez")
    usuarios.insertar(otro)
    a, b = SolicitudDominio("uno", ".com", cliente), SolicitudDominio("dos", ".net", otro)
    solicitudes.insertar(a)
    solicitudes.insertar(b)
    assert [s.id for s in solicitudes.buscar_por_solicitante(cliente.id)] == [a.id]
    assert [s.id for s in solicitudes.buscar_por_solicitante(otro.id)] == [b.id]
    assert solicitudes.buscar_por_solicitante(999999) == []
    assert [s.id for s in solicitudes.buscar_por_filtro("pedro")] == [b.id]
    assert [s.id for s in solicitudes.buscar_por_filtro(".com")] == [a.id]
    assert len(solicitudes.buscar_por_filtro("")) == 2
    with pytest.raises(NoEncontradoError):
        solicitudes.buscar_por_id(999999)
