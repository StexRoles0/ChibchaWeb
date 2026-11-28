"""Comisiones (COM): liquidación mensual con la BD, consulta y cheque manual (RF-09, RF-10, RF-11)."""

from __future__ import annotations

from datetime import date

from chibchaweb.dominio.facturacion import Comision, mes_a_fecha
from chibchaweb.dominio.repositorios import RepositorioComision
from chibchaweb.servicio.dto import CalculoComisionesDTO, ChequeDTO, ComisionDTO


def _a_dto(c: Comision) -> ComisionDTO:
    cheque = c.cheque
    return ComisionDTO(
        id=c.id,  # type: ignore[arg-type]
        id_distribuidor=c.beneficiario.id,  # type: ignore[arg-type]
        distribuidor=c.beneficiario.nombre,
        codigo=c.beneficiario.codigo,
        mes=c.mes,
        fecha_inicio=c.fecha_inicio.isoformat(),
        fecha_fin=c.fecha_fin.isoformat(),
        clientes_referidos=c.clientes_referidos,
        categoria=c.nombre_categoria,
        porcentaje=f"{c.porcentaje:.2f}",
        base=f"{c.base:.2f}",
        monto=f"{c.calcular_monto():.2f}",
        pagada=c.tiene_cheque(),
        cheque=_a_cheque_dto(cheque) if cheque is not None else None,
    )


def _a_cheque_dto(cheque) -> ChequeDTO:
    return ChequeDTO(cheque.numero, cheque.fecha_emision.isoformat(), f"{cheque.monto:.2f}")


class ServicioComisiones:
    """Liquidación de comisiones y registro de cheques (módulo COM).

    La categoría, el porcentaje y los clientes referidos de cada comisión los asigna el trigger RN-11 de la BD; el
    servicio no los calcula.
    """

    def __init__(self, comisiones: RepositorioComision):
        self._comisiones = comisiones

    def calcular_comisiones(self, mes: str | None) -> CalculoComisionesDTO:
        """RF-09. Liquida el mes ``AAAA-MM`` con ``pr_calcular_comisiones`` y devuelve cuántas comisiones tiene.

        Un formato inválido es ``ValidacionError`` (campo ``mes``); un mes sin terminar o ya liquidado lo rechaza la
        BD como ``ReglaNegocioError`` con su mensaje.
        """
        primer_dia = mes_a_fecha(mes)
        liquidadas = self._comisiones.calcular_mes(primer_dia)
        return CalculoComisionesDTO(primer_dia.strftime("%Y-%m"), liquidadas)

    def consultar_comisiones(self, mes: str | None = None) -> list[ComisionDTO]:
        """RF-09/RF-10. Comisiones del mes ``AAAA-MM`` (o todas); mes descendente y nombre del distribuidor."""
        primer_dia: date | None = mes_a_fecha(mes) if (mes or "").strip() else None
        return [_a_dto(c) for c in self._comisiones.listar_por_mes(primer_dia)]

    def consultar_comisiones_de_distribuidor(self, id_distribuidor: int) -> list[ComisionDTO]:
        """RF-11. Solo las comisiones del distribuidor de la sesión, mes descendente."""
        return [_a_dto(c) for c in self._comisiones.listar_por_distribuidor(id_distribuidor)]

    def registrar_cheque(self, id_comision: int, numero: str | None, fecha_emision: date | None) -> ChequeDTO:
        """RF-10. Cheque manual a nombre del distribuidor por el monto de la comisión.

        404 si la comisión no existe; 409 ``ESTADO_INVALIDO`` si ya tiene cheque; 409 ``DUPLICADO`` en ``numero`` si
        el número ya existe; 422 ``VALIDACION`` si el número o la fecha no son válidos.
        """
        comision = self._comisiones.buscar_por_id(id_comision)
        cheque = comision.emitir_cheque(numero or "", fecha_emision)
        self._comisiones.registrar_cheque(comision)
        return _a_cheque_dto(cheque)
