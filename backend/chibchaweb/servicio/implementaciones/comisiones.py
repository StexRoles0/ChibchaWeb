"""Comisiones (COM): liquidación diaria de distribuidores y emisión de cheques."""

from __future__ import annotations

import logging
from datetime import date

from chibchaweb.dominio.errores import ContingenciaActivaError, ErrorDominio
from chibchaweb.dominio.facturacion import Cheque
from chibchaweb.dominio.integraciones import Notificador
from chibchaweb.dominio.repositorios import RepositorioComision, RepositorioUsuario
from chibchaweb.servicio._tiempo import hoy
from chibchaweb.servicio.dto import LiquidacionComision, ResultadoEmision
from chibchaweb.servicio.interfaces import ServicioComisiones

_registro = logging.getLogger(__name__)
_INTENTOS_PARA_AVISAR = 3  # RN-27


class ServicioComisionesImpl(ServicioComisiones):
    def __init__(
        self,
        comisiones: RepositorioComision,
        usuarios: RepositorioUsuario,
        notificador: Notificador,
        correo_administrador: str,
    ):
        self._comisiones = comisiones
        self._usuarios = usuarios
        self._notificador = notificador
        self._correo_administrador = correo_administrador  # P-06

    def calcular_comision(self, fecha: date) -> int:
        """CU-COM-01 (RN-25 a RN-27). Liquida a cada distribuidor pendiente y devuelve cuántos liquidó sin fallar.

        Si hay comisión se guarda y se emite su cheque (``generar_cheque``). Si la liquidación de uno falla se
        registra el intento y, al tercero, se avisa al administrador; los demás siguen. Si la BD cae
        (``ContingenciaActivaError``) el lote se detiene: el evento quedó respaldado.
        """
        liquidados = 0
        for distribuidor in self._usuarios.buscar_distribuidores_por_liquidar(fecha):
            id_distribuidor = distribuidor.id
            if not distribuidor.requiere_liquidacion(fecha):
                continue
            try:
                comision = distribuidor.liquidar(fecha)
                id_comision = self._comisiones.insertar(comision) if comision is not None else None
                distribuidor.reiniciar_intentos()
                self._usuarios.actualizar(distribuidor)
            except ContingenciaActivaError:
                raise
            except Exception:
                _registro.exception("Falló la liquidación del distribuidor %s", id_distribuidor)
                self._registrar_fallo(id_distribuidor)  # type: ignore[arg-type]
                continue
            liquidados += 1
            if comision is not None:
                emision = self.generar_cheque(
                    LiquidacionComision(id_comision, id_distribuidor, comision.calcular_monto())  # type: ignore[arg-type]
                )
                if not emision.exito:
                    _registro.error("No se emitió el cheque de la comisión %s", id_comision)
        return liquidados

    def generar_cheque(self, liquidacion: LiquidacionComision) -> ResultadoEmision:
        """CU-COM-02 (RN-28). ``CHQ-<año>-<id de la comisión con 6 dígitos>``; ``False`` si ya tiene cheque."""
        comision = self._comisiones.buscar_por_id(liquidacion.id_comision)
        emision = hoy()
        try:
            cheque = Cheque(
                f"CHQ-{emision.year}-{liquidacion.id_comision:06d}",
                comision.beneficiario.nombre,
                liquidacion.monto_comision,
                emision,
            )
        except ErrorDominio:
            return ResultadoEmision(False)
        if not comision.asociar_cheque(cheque):
            return ResultadoEmision(False)
        try:
            self._comisiones.actualizar(comision)
        except ContingenciaActivaError:
            return ResultadoEmision(True, cheque.numero, True)
        return ResultadoEmision(True, cheque.numero)

    def _registrar_fallo(self, id_distribuidor: int) -> None:
        """Se vuelve a cargar al distribuidor: el que falló pudo quedar a medias en memoria."""
        distribuidor = self._usuarios.buscar_por_id(id_distribuidor)
        intentos = distribuidor.registrar_intento_fallido()  # type: ignore[attr-defined]
        self._usuarios.actualizar(distribuidor)
        if intentos >= _INTENTOS_PARA_AVISAR:
            self._notificador.notificar(
                self._correo_administrador,
                "Liquidación de comisión atascada",
                f"La liquidación del distribuidor {distribuidor.nombre} falló {intentos} veces seguidas.",
            )
