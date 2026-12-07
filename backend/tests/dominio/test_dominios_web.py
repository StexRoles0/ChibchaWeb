"""Solicitud de dominio y Builder del XML: RN-16, RN-17 y RN-22."""

import xml.etree.ElementTree as ET
from datetime import date, datetime

import pytest
from freezegun import freeze_time

from chibchaweb.dominio._comun import ZONA
from chibchaweb.dominio.dominios_web import ConstructorSolicitud, ConstructorXML, EstadoSolicitud, SolicitudDominio
from chibchaweb.dominio.errores import EstadoInvalidoError, ValidacionError
from tests.falsos import RegistradorDominioFalso

FECHA = datetime(2026, 11, 16, 10, 30, tzinfo=ZONA)


def _solicitud(cliente, nombre="tiendalaura", extension=".co"):
    return SolicitudDominio(nombre, extension, cliente, fecha_solicitud=FECHA)


# --- RN-21 formato -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("nombre", "extension"),
    [("tiendalaura", ".co"), ("a", ".com"), ("mi-tienda-2", ".net"), ("x" * 63, ".org"), ("TiendaLaura", "co")],
)
def test_rn21_formatos_validos(cliente, nombre, extension):
    assert _solicitud(cliente, nombre, extension).es_valida() is True


@pytest.mark.parametrize(
    ("nombre", "extension"),
    [
        ("", ".co"),
        ("-tienda", ".co"),
        ("tienda-", ".co"),
        ("x" * 64, ".co"),
        ("mi tienda", ".co"),
        ("tienda_laura", ".co"),
        ("tiendá", ".co"),
        ("tienda", ".io"),
        ("tienda", ""),
    ],
)
def test_rn21_formatos_invalidos_devuelven_false(cliente, nombre, extension):
    assert _solicitud(cliente, nombre, extension).es_valida() is False


def test_rn21_nombre_se_guarda_en_minusculas(cliente):
    s = _solicitud(cliente, " TiendaLaura ", "CO")
    assert s.nombre == "tiendalaura" and s.extension == ".co" and s.dominio_completo() == "tiendalaura.co"


# --- RN-23 estados ----------------------------------------------------------------------------


@freeze_time("2026-11-16 16:00:00")
def test_rn23_envio_exitoso_queda_enviada_con_fecha(cliente):
    s = _solicitud(cliente)
    assert s.requiere_envio() and s.estado is EstadoSolicitud.REGISTRADA and s.fecha_envio is None
    registrador = RegistradorDominioFalso()
    assert s.enviar(registrador, "<xml/>") is True
    assert s.estado is EstadoSolicitud.ENVIADA and not s.requiere_envio()
    assert s.fecha_envio == datetime(2026, 11, 16, 11, 0, tzinfo=ZONA)
    assert registrador.enviados == ["<xml/>"]


def test_rn23_falla_de_red_queda_pendiente_de_reenvio_y_devuelve_false(cliente):
    s = _solicitud(cliente, "caida")
    assert s.enviar(RegistradorDominioFalso(), s.generar_documento(ConstructorXML())) is False
    assert s.estado is EstadoSolicitud.PENDIENTE_REENVIO and s.fecha_envio is None
    assert s.requiere_envio() is True


def test_rn23_una_pendiente_de_reenvio_se_puede_reenviar(cliente):
    s = SolicitudDominio("tienda", ".co", cliente, id=1, estado=EstadoSolicitud.PENDIENTE_REENVIO)
    assert s.requiere_envio() is True
    assert s.enviar(RegistradorDominioFalso(), "<xml/>") is True
    assert s.estado is EstadoSolicitud.ENVIADA and s.fecha_envio is not None


def test_rn23_una_excepcion_del_registrador_tambien_deja_pendiente(cliente):
    class RegistradorRoto(RegistradorDominioFalso):
        def enviar(self, documento):
            raise TimeoutError("sin respuesta")

    s = _solicitud(cliente)
    assert s.enviar(RegistradorRoto(), "<xml/>") is False
    assert s.estado is EstadoSolicitud.PENDIENTE_REENVIO


def test_rn23_una_enviada_no_se_vuelve_a_enviar(cliente):
    s = SolicitudDominio("tienda", ".co", cliente, id=1, estado=EstadoSolicitud.ENVIADA, fecha_envio=FECHA)
    registrador = RegistradorDominioFalso()
    assert s.requiere_envio() is False
    assert s.enviar(registrador, "<xml/>") is False
    assert s.estado is EstadoSolicitud.ENVIADA and registrador.enviados == []


def test_solicitud_validaciones(cliente):
    with pytest.raises(ValidacionError):
        SolicitudDominio("a", ".co", None)  # type: ignore[arg-type]
    with pytest.raises(ValidacionError):
        SolicitudDominio("a", ".co", cliente, estado="ENVIADA")  # type: ignore[arg-type]
    s = _solicitud(cliente)
    assert s.solicitante is cliente and s.fecha_solicitud == FECHA and "tiendalaura.co" in repr(s)
    assert [e.value for e in EstadoSolicitud] == ["REGISTRADA", "ENVIADA", "PENDIENTE_REENVIO"]


# --- RN-22 Builder -----------------------------------------------------------------------------


def test_rn22_director_produce_el_xml_del_anexo(cliente):
    xml = _solicitud(cliente).generar_documento(ConstructorXML())
    assert xml == (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<solicitudDominio>\n"
        "  <solicitante><nombre>Laura Gómez</nombre><correo>laura@correo.co</correo></solicitante>\n"
        "  <dominio><nombre>tiendalaura</nombre><extension>.co</extension></dominio>\n"
        "  <fecha>2026-11-16T10:30:00-05:00</fecha>\n"
        "</solicitudDominio>\n"
    )
    raiz = ET.fromstring(xml.encode("utf-8"))
    assert raiz.find("dominio/nombre").text == "tiendalaura"


def test_rn22_director_llama_los_pasos_en_orden(cliente):
    class ConstructorEspia(ConstructorSolicitud):
        def __init__(self):
            self.pasos = []

        def iniciar_documento(self):
            self.pasos.append("iniciar")

        def agregar_solicitante(self, c):
            self.pasos.append(("solicitante", c))

        def agregar_dominio(self, nombre, extension):
            self.pasos.append(("dominio", nombre, extension))

        def agregar_fecha(self, fecha):
            self.pasos.append(("fecha", fecha))

        def obtener_resultado(self):
            self.pasos.append("resultado")
            return "DOC"

    espia = ConstructorEspia()
    assert _solicitud(cliente).generar_documento(espia) == "DOC"
    assert espia.pasos == [
        "iniciar",
        ("solicitante", cliente),
        ("dominio", "tiendalaura", ".co"),
        ("fecha", FECHA),
        "resultado",
    ]


def test_rn22_constructor_xml_escapa_y_controla_su_ciclo(nuevo_cliente):
    c = ConstructorXML()
    assert c.contenido == ""
    with pytest.raises(EstadoInvalidoError):
        c.agregar_dominio("a", ".co")
    with pytest.raises(EstadoInvalidoError):
        c.obtener_resultado()
    c.iniciar_documento()
    c.agregar_solicitante(nuevo_cliente(nombre="Ana & <Co>"))
    c.agregar_fecha(date(2026, 11, 16))
    c.agregar_fecha(datetime(2026, 11, 16, 8, 0))  # sin zona: se asume Bogotá
    resultado = c.obtener_resultado()
    assert "Ana &amp; &lt;Co&gt;" in resultado and "<fecha>2026-11-16</fecha>" in resultado
    assert "2026-11-16T08:00:00-05:00" in resultado
    assert c.obtener_resultado() == resultado  # cerrar dos veces no duplica
    with pytest.raises(EstadoInvalidoError):
        c.agregar_dominio("a", ".co")
    with pytest.raises(TypeError):
        ConstructorSolicitud()  # type: ignore[abstract]
