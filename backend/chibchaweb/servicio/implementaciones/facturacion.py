"""Facturación (FAC): cobro automático diario de las suscripciones."""

from __future__ import annotations

import logging
from datetime import date

from chibchaweb.dominio.errores import ContingenciaActivaError, ErrorDominio
from chibchaweb.dominio.hospedaje import EstadoSuscripcion
from chibchaweb.dominio.integraciones import Notificador, PasarelaPago
from chibchaweb.dominio.repositorios import RepositorioSuscripcion
from chibchaweb.servicio.interfaces import ServicioFacturacion

_registro = logging.getLogger(__name__)


class ServicioFacturacionImpl(ServicioFacturacion):
    def __init__(self, pasarela: PasarelaPago, suscripciones: RepositorioSuscripcion, notificador: Notificador):
        self._pasarela = pasarela
        self._suscripciones = suscripciones
        self._notificador = notificador

    def cargar_pago(self, fecha: date) -> int:
        """CU-FAC-01 (RN-17, RN-18). Cobra las suscripciones por cobrar de la fecha y devuelve cuántas procesó.

        Un fallo de cobro no detiene el lote. Si la suscripción queda ``SUSPENDIDA`` se avisa al cliente. Si la BD cae
        (``ContingenciaActivaError``) el lote se detiene: el evento quedó respaldado.
        """
        procesadas = 0
        for suscripcion in self._suscripciones.buscar_por_cobrar(fecha):
            if not suscripcion.requiere_cobro(fecha):
                continue
            try:
                suscripcion.cobrar(self._pasarela)
                self._suscripciones.actualizar(suscripcion)
            except ContingenciaActivaError:
                raise
            except ErrorDominio:
                _registro.exception("No se pudo cobrar la suscripción %s", suscripcion.id)
                continue
            procesadas += 1
            if suscripcion.estado is EstadoSuscripcion.SUSPENDIDA:
                self._avisar_suspension(suscripcion)
        return procesadas

    def _avisar_suspension(self, suscripcion) -> None:
        entregado = self._notificador.notificar(
            suscripcion.titular.correo,
            "Servicio suspendido por falta de pago",
            f"Su sitio {suscripcion.sitio.subdominio} fue suspendido tras cuatro intentos de cobro fallidos. "
            "Actualice su medio de pago para reactivarlo.",
        )
        if not entregado:
            _registro.warning("No se pudo avisar la suspensión de la suscripción %s", suscripcion.id)
