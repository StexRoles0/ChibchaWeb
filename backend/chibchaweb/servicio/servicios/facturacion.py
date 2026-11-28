"""Facturación (FAC): renovación automática de las suscripciones vencidas (RF-08)."""

from __future__ import annotations

import logging
from datetime import date

from chibchaweb.dominio.errores import ContingenciaActivaError, ErrorDominio
from chibchaweb.dominio.facturacion import ResultadoRenovacion
from chibchaweb.dominio.integraciones import PasarelaPago
from chibchaweb.dominio.repositorios import RepositorioSuscripcion
from chibchaweb.servicio.dto import ResultadoCargaDTO

_registro = logging.getLogger(__name__)


class ServicioFacturacion:
    """Cobro automático periódico (módulo FAC). Lo dispara el programador de tareas."""

    def __init__(self, pasarela: PasarelaPago, suscripciones: RepositorioSuscripcion):
        self._pasarela = pasarela
        self._suscripciones = suscripciones

    def cargar_pago(self, fecha_corte: date) -> ResultadoCargaDTO:
        """RF-08. Renueva las suscripciones activas con ``fecha_corte`` ≤ ``fecha_corte`` y cuenta los resultados.

        - Por cada suscripción pide la referencia a la pasarela (``None`` si rechaza, falla o la tarjeta está
          vencida: en ese caso ni se llama) y ejecuta ``pr_registrar_renovacion`` en su propia transacción.
        - La BD decide el resultado: ``EXITOSO`` (avanza el corte), ``FALLIDO`` o ``TARJETA_VENCIDA`` (la
          suscripción queda inactiva).
        - Si la BD cae (``ContingenciaActivaError``) el lote se **detiene**. Un error de una sola suscripción se
          registra (solo su id, nunca datos de tarjeta) y el lote continúa.
        """
        exitosos = fallidos = vencidas = errores = 0
        for suscripcion in self._suscripciones.buscar_vencidas(fecha_corte):
            if not suscripcion.activa or not suscripcion.esta_vencida(fecha_corte):
                continue
            referencia = suscripcion.autorizar_cobro(self._pasarela, fecha_corte)
            try:
                resultado = self._suscripciones.registrar_renovacion(suscripcion.id, referencia, fecha_corte)  # type: ignore[arg-type]
            except ContingenciaActivaError as exc:
                procesados = exitosos + fallidos + vencidas
                raise ContingenciaActivaError(
                    f"{exc.mensaje} El lote de cobros se detuvo tras {procesados} renovaciones procesadas."
                ) from exc
            except ErrorDominio:
                _registro.error("No se pudo renovar la suscripción %s", suscripcion.id)
                errores += 1
                continue
            if resultado is ResultadoRenovacion.EXITOSO:
                exitosos += 1
            elif resultado is ResultadoRenovacion.FALLIDO:
                fallidos += 1
            else:
                vencidas += 1
        return ResultadoCargaDTO(exitosos, fallidos, vencidas, errores)
