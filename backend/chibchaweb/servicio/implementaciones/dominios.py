"""Dominios (DOM): validación, registro y envío de la solicitud de dominio (D-19: registrar y luego enviar)."""

from __future__ import annotations

import threading

from chibchaweb.dominio.cuentas import Cliente
from chibchaweb.dominio.dominios_web import ConstructorSolicitud, SolicitudDominio
from chibchaweb.dominio.errores import ContingenciaActivaError, DuplicadoError, NoEncontradoError
from chibchaweb.dominio.integraciones import RegistradorDominio
from chibchaweb.dominio.repositorios import RepositorioSolicitudDominio, RepositorioUsuario
from chibchaweb.servicio.dto import (
    DatosSolicitudDominio,
    ResultadoEnvio,
    ResultadoOperacion,
    ResultadoValidacion,
)
from chibchaweb.servicio.implementaciones._comun import en_contingencia, exito, fallo, validacion
from chibchaweb.servicio.interfaces import ServicioDominios


class ServicioDominiosImpl(ServicioDominios):
    def __init__(
        self,
        constructor: ConstructorSolicitud,
        registrador: RegistradorDominio,
        solicitudes: RepositorioSolicitudDominio,
        usuarios: RepositorioUsuario,
    ):
        self._constructor = constructor
        self._registrador = registrador
        self._solicitudes = solicitudes
        self._usuarios = usuarios
        self._candado = threading.Lock()  # el constructor guarda estado: un documento a la vez

    def validar_solicitud(self, solicitud: DatosSolicitudDominio) -> ResultadoValidacion:
        """CU-DOM-01 (RN-21). ``SolicitudDominio.es_valida`` evalúa nombre y extensión juntos: se prueba cada uno."""
        cliente = self._cliente(solicitud.id_cliente)
        errores = []
        if not SolicitudDominio(solicitud.nombre, ".com", cliente).es_valida():
            errores.append("nombre: Use letras, dígitos y guiones (1 a 63), sin guion al inicio ni al final")
        if not SolicitudDominio("a", solicitud.extension, cliente).es_valida():
            errores.append("extension: La extensión debe ser .com, .co, .net o .org")
        return validacion(errores)

    def registrar_solicitud_dominio(self, solicitud: DatosSolicitudDominio) -> ResultadoOperacion:
        """CU-DOM-01. Guarda la solicitud en ``REGISTRADA``; el envío es un paso posterior (D-19)."""
        cliente = self._cliente(solicitud.id_cliente)
        nueva = SolicitudDominio(solicitud.nombre, solicitud.extension, cliente)
        if not nueva.es_valida():
            return fallo("El nombre o la extensión del dominio no son válidos")
        try:
            return exito("Solicitud de dominio registrada", self._solicitudes.insertar(nueva))
        except ContingenciaActivaError:
            return en_contingencia()
        except DuplicadoError as error:
            return fallo(f"{error.campo}: {error.mensaje}")

    def generar_y_enviar_solicitud_xml(self, datos_solicitud: DatosSolicitudDominio) -> ResultadoEnvio:
        """CU-DOM-02 (RN-22, RN-23). Busca la solicitud registrada, arma el XML con el Builder y lo envía; queda
        ``ENVIADA`` o ``PENDIENTE_REENVIO``."""
        dominio = f"{datos_solicitud.nombre.strip().lower()}{datos_solicitud.extension.strip().lower()}"
        solicitud = next(
            (
                s
                for s in sorted(
                    self._solicitudes.buscar_por_solicitante(datos_solicitud.id_cliente), key=lambda s: s.id or 0
                )
                if s.dominio_completo() == dominio and s.requiere_envio()
            ),
            None,
        )
        if solicitud is None:
            return ResultadoEnvio(datos_solicitud, False, "", "No hay una solicitud registrada pendiente de envío")
        with self._candado:
            documento = solicitud.generar_documento(self._constructor)
        enviado = solicitud.enviar(self._registrador, documento)
        causa = None if enviado else "El registrador no respondió; la solicitud quedó pendiente de reenvío"
        try:
            self._solicitudes.actualizar(solicitud)
        except ContingenciaActivaError:
            causa = causa or "El estado de la solicitud quedó respaldado y se confirmará al restablecerse el servicio"
        return ResultadoEnvio(datos_solicitud, enviado, documento, causa)

    def _cliente(self, id_cliente: int) -> Cliente:
        usuario = self._usuarios.buscar_por_id(id_cliente)
        if not isinstance(usuario, Cliente):
            raise NoEncontradoError(f"No existe el cliente {id_cliente}")
        return usuario
