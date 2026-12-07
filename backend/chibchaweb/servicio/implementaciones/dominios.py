"""Dominios (DOM): validar, enviar el XML y registrar la solicitud (orden del DA, D-27)."""

from __future__ import annotations

import threading
import time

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

_VIGENCIA_ENVIO_S = 15 * 60  # el resultado del envío se descarta si no se registra en 15 minutos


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
        self._cerrojo_envios = threading.Lock()
        self._envios: dict[tuple[int, str], tuple[SolicitudDominio, float]] = {}  # resultado del último envío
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

    def generar_y_enviar_solicitud_xml(self, datos_solicitud: DatosSolicitudDominio) -> ResultadoEnvio:
        """CU-DOM-02 (RN-22, RN-23). Arma la solicitud en memoria (no busca solicitudes en la BD), genera el XML con
        el Builder y lo envía; queda ``ENVIADA`` o ``PENDIENTE_REENVIO``. El servicio recuerda el resultado por
        ``(id_cliente, dominio)`` para ``registrar_solicitud_dominio`` (D-27)."""
        solicitud = SolicitudDominio(
            datos_solicitud.nombre, datos_solicitud.extension, self._cliente(datos_solicitud.id_cliente)
        )
        if not solicitud.es_valida():
            return ResultadoEnvio(datos_solicitud, False, "", "El nombre o la extensión del dominio no son válidos")
        with self._candado:
            documento = solicitud.generar_documento(self._constructor)
        enviado = solicitud.enviar(self._registrador, documento)
        self._recordar(datos_solicitud.id_cliente, solicitud)
        causa = None if enviado else "El registrador no respondió; la solicitud quedó pendiente de reenvío"
        return ResultadoEnvio(datos_solicitud, enviado, documento, causa)

    def registrar_solicitud_dominio(self, solicitud: DatosSolicitudDominio) -> ResultadoOperacion:
        """CU-DOM-01. Guarda la solicitud con una sola escritura, con el estado que dejó el envío (``ENVIADA`` o
        ``PENDIENTE_REENVIO``) o ``REGISTRADA`` si no hubo envío previo (D-27)."""
        nueva = self._consumir(solicitud.id_cliente, solicitud)
        if nueva is None:
            nueva = SolicitudDominio(solicitud.nombre, solicitud.extension, self._cliente(solicitud.id_cliente))
        if not nueva.es_valida():
            return fallo("El nombre o la extensión del dominio no son válidos")
        try:
            return exito("Solicitud de dominio registrada", self._solicitudes.insertar(nueva))
        except ContingenciaActivaError:
            return en_contingencia()
        except DuplicadoError as error:
            return fallo(f"{error.campo}: {error.mensaje}")

    # --- resultado del envío recordado ------------------------------------------------------------
    @staticmethod
    def _clave(id_cliente: int, datos: DatosSolicitudDominio) -> tuple[int, str]:
        return id_cliente, f"{datos.nombre.strip().lower()}{datos.extension.strip().lower()}"

    def _recordar(self, id_cliente: int, solicitud: SolicitudDominio) -> None:
        ahora = time.monotonic()
        with self._cerrojo_envios:
            self._envios = {k: v for k, v in self._envios.items() if v[1] > ahora}  # descarta los vencidos
            self._envios[(id_cliente, solicitud.dominio_completo())] = (solicitud, ahora + _VIGENCIA_ENVIO_S)

    def _consumir(self, id_cliente: int, datos: DatosSolicitudDominio) -> SolicitudDominio | None:
        with self._cerrojo_envios:
            recordado = self._envios.pop(self._clave(id_cliente, datos), None)
        if recordado is None or recordado[1] <= time.monotonic():
            return None
        return recordado[0]

    def _cliente(self, id_cliente: int) -> Cliente:
        usuario = self._usuarios.buscar_por_id(id_cliente)
        if not isinstance(usuario, Cliente):
            raise NoEncontradoError(f"No existe el cliente {id_cliente}")
        return usuario
