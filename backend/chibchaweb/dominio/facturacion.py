"""Facturación y comisiones (DC-MDO-01): pagos, comisiones y cheques.

La categoría y el porcentaje de cada comisión los asigna el trigger RN-11 de la BD; el dominio no los calcula."""

from __future__ import annotations

import enum
import re
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from chibchaweb.dominio._comun import a_decimal, ahora, misma_entidad, propiedad_id, redondear, texto_obligatorio
from chibchaweb.dominio.errores import EstadoInvalidoError, ReglaNegocioError, ValidacionError

if TYPE_CHECKING:
    from chibchaweb.dominio.cuentas import Distribuidor
    from chibchaweb.dominio.hospedaje import Suscripcion

_PATRON_MES = re.compile(r"^([0-9]{4})-(0[1-9]|1[0-2])$")


def mes_a_fecha(mes: str | None) -> date:
    """``"2026-10"`` -> ``date(2026, 10, 1)``, el día 1 que espera ``pr_calcular_comisiones`` (RF-09, RN-09).

    Lanza ``ValidacionError`` en el campo ``mes`` si el formato no es ``AAAA-MM``.
    """
    coincidencia = _PATRON_MES.match((mes or "").strip())
    if coincidencia is None:
        raise ValidacionError("mes", "El mes debe tener el formato AAAA-MM, por ejemplo 2026-10")
    return date(int(coincidencia.group(1)), int(coincidencia.group(2)), 1)


class ResultadoRenovacion(enum.Enum):
    """Resultado que devuelve ``pr_registrar_renovacion`` (RF-08)."""

    EXITOSO = "EXITOSO"
    FALLIDO = "FALLIDO"
    TARJETA_VENCIDA = "TARJETA_VENCIDA"


class EstadoPago(enum.Enum):
    """Resultados posibles de un cobro."""

    EXITOSO = "EXITOSO"
    FALLIDO = "FALLIDO"


class Pago:
    """Resultado de un intento de cobro periódico sobre una suscripción."""

    id = propiedad_id()

    def __init__(
        self,
        monto: Decimal,
        estado: EstadoPago,
        suscripcion: Suscripcion,
        id: int | None = None,
        fecha: datetime | None = None,
        referencia_franquicia: str | None = None,
        comisionado: bool = False,
    ):
        self._id = id
        self._monto = a_decimal(monto, "monto")
        if self._monto <= 0:
            raise ValidacionError("monto", "El monto del pago debe ser mayor que cero")
        if not isinstance(estado, EstadoPago):
            raise ValidacionError("estado", "Estado de pago inválido")
        if suscripcion is None:
            raise ValidacionError("suscripcion", "El pago necesita una suscripción")
        referencia = (referencia_franquicia or "").strip() or None
        if estado is EstadoPago.EXITOSO and referencia is None:
            raise ValidacionError("referenciaFranquicia", "Un pago exitoso necesita la referencia del procesador")
        if estado is EstadoPago.FALLIDO and (referencia is not None or comisionado):
            raise ValidacionError("estado", "Un pago fallido no tiene referencia ni sustenta comisiones")
        if referencia is not None and len(referencia) > 100:
            raise ValidacionError("referenciaFranquicia", "La referencia admite máximo 100 caracteres")
        self._estado = estado
        self._suscripcion = suscripcion
        self._fecha = fecha or ahora()
        self._referencia_franquicia = referencia
        self._comisionado = bool(comisionado)

    @property
    def monto(self) -> Decimal:
        return self._monto

    @property
    def fecha(self) -> datetime:
        return self._fecha

    @property
    def estado(self) -> EstadoPago:
        return self._estado

    @property
    def referencia_franquicia(self) -> str | None:
        return self._referencia_franquicia

    @property
    def comisionado(self) -> bool:
        return self._comisionado

    @property
    def suscripcion(self) -> Suscripcion:
        return self._suscripcion

    def es_exitoso(self) -> bool:
        return self._estado is EstadoPago.EXITOSO

    def esta_disponible_para_comision(self) -> bool:
        return self.es_exitoso() and not self._comisionado

    def marcar_comisionado(self) -> None:
        if not self.esta_disponible_para_comision():
            raise ReglaNegocioError("El pago no está disponible para comisión")
        self._comisionado = True

    def __repr__(self) -> str:
        return f"Pago(id={self._id!r}, monto={self._monto}, estado={self._estado.value})"


class Cheque:
    """Cheque emitido a un distribuidor por el monto de una comisión. Su emisión es irreversible."""

    id = propiedad_id()

    def __init__(self, numero: str, beneficiario: str, monto: Decimal, fecha_emision: date, id: int | None = None):
        self._id = id
        self._numero = texto_obligatorio(numero, "numero", 30)  # RF-10: lo escribe quien registra el cheque
        self._beneficiario = texto_obligatorio(beneficiario, "beneficiario", 120)
        self._monto = redondear(a_decimal(monto, "monto"))
        if self._monto <= 0:
            raise ValidacionError("monto", "El monto del cheque debe ser mayor que cero")
        if not isinstance(fecha_emision, date):
            raise ValidacionError("fechaEmision", "La fecha de emisión es obligatoria")
        self._fecha_emision = fecha_emision

    @property
    def numero(self) -> str:
        return self._numero

    @property
    def beneficiario(self) -> str:
        return self._beneficiario

    @property
    def monto(self) -> Decimal:
        return self._monto

    @property
    def fecha_emision(self) -> date:
        return self._fecha_emision

    def monto_en_letras(self) -> str:
        """RN-21: p. ej. ``CINCUENTA Y CUATRO DÓLARES CON 00/100``."""
        enteros = int(self._monto)
        centavos = int((self._monto - enteros) * 100)
        if enteros == 1:
            moneda = "UN DÓLAR"
        else:
            palabras = _apocopar(_en_letras(enteros))
            de = " DE" if enteros >= 1_000_000 and enteros % 1_000_000 == 0 else ""
            moneda = f"{palabras}{de} DÓLARES"
        return f"{moneda} CON {centavos:02d}/100"

    def __repr__(self) -> str:
        return f"Cheque(id={self._id!r}, numero={self._numero!r}, monto={self._monto})"


class Comision:
    """Liquidación de un periodo para un distribuidor, con categoría y porcentaje históricos."""

    id = propiedad_id()

    def __init__(
        self,
        fecha_inicio: date,
        fecha_fin: date,
        clientes_referidos: int,
        nombre_categoria: str,
        porcentaje: Decimal,
        beneficiario: Distribuidor,
        id: int | None = None,
        pagos_base: list[Pago] | None = None,
        cheque: Cheque | None = None,
        base: Decimal | None = None,
    ):
        if not isinstance(fecha_inicio, date) or not isinstance(fecha_fin, date):
            raise ValidacionError("fechaInicio", "El periodo de la comisión es obligatorio")
        if fecha_fin < fecha_inicio:
            raise ValidacionError("fechaFin", "La fecha fin no puede ser anterior a la de inicio")
        if not isinstance(clientes_referidos, int) or clientes_referidos < 0:
            raise ValidacionError("clientesReferidos", "Los clientes referidos deben ser un entero ≥ 0")
        if beneficiario is None:
            raise ValidacionError("beneficiario", "La comisión necesita un beneficiario")
        self._id = id
        self._fecha_inicio = fecha_inicio
        self._fecha_fin = fecha_fin
        self._clientes_referidos = clientes_referidos
        self._nombre_categoria = texto_obligatorio(nombre_categoria, "nombreCategoria", 20)
        self._porcentaje = a_decimal(porcentaje, "porcentaje")
        if not Decimal("0") < self._porcentaje <= Decimal("1"):
            raise ValidacionError("porcentaje", "El porcentaje debe estar entre 0 y 1")
        self._beneficiario = beneficiario
        self._pagos_base: list[Pago] = list(pagos_base or [])
        self._cheque = cheque
        # Base ya sumada por la BD cuando la comisión se carga sin sus pagos (listados de RF-09, RF-10 y RF-11).
        self._base = a_decimal(base, "base") if base is not None else None

    @property
    def mes(self) -> str:
        """Mes liquidado, ``AAAA-MM``."""
        return self._fecha_inicio.strftime("%Y-%m")

    @property
    def base(self) -> Decimal:
        """Suma de los pagos base (``pago.monto`` con este ``id_comision``)."""
        if self._pagos_base:
            return sum((p.monto for p in self._pagos_base), Decimal("0"))
        return self._base if self._base is not None else Decimal("0")

    @property
    def fecha_inicio(self) -> date:
        return self._fecha_inicio

    @property
    def fecha_fin(self) -> date:
        return self._fecha_fin

    @property
    def clientes_referidos(self) -> int:
        return self._clientes_referidos

    @property
    def nombre_categoria(self) -> str:
        return self._nombre_categoria

    @property
    def porcentaje(self) -> Decimal:
        return self._porcentaje

    @property
    def beneficiario(self) -> Distribuidor:
        return self._beneficiario

    @property
    def pagos_base(self) -> tuple[Pago, ...]:
        return tuple(self._pagos_base)

    @property
    def cheque(self) -> Cheque | None:
        return self._cheque

    def agregar_pago_base(self, pago: Pago) -> None:
        """RN-20: solo pagos exitosos, sin comisionar, del periodo y de un referido del beneficiario."""
        if not pago.esta_disponible_para_comision():
            raise ReglaNegocioError("El pago no está disponible para comisión")
        fecha = pago.fecha.date() if isinstance(pago.fecha, datetime) else pago.fecha
        if not self._fecha_inicio <= fecha <= self._fecha_fin:
            raise ReglaNegocioError("El pago está fuera del periodo liquidado")
        if not misma_entidad(pago.suscripcion.titular.distribuidor, self._beneficiario):
            raise ReglaNegocioError("El pago no es de un cliente referido por el distribuidor")
        pago.marcar_comisionado()
        self._pagos_base.append(pago)

    def calcular_monto(self) -> Decimal:
        """RF-09: ``round(base × porcentaje, 2)`` con HALF_UP, igual que el procedimiento de la BD."""
        return redondear(self.base * self._porcentaje)

    def emitir_cheque(self, numero: str, fecha_emision: date | None) -> Cheque:
        """RF-10: cheque manual a nombre del distribuidor por el monto de la comisión.

        - Si la comisión ya tiene cheque: ``EstadoInvalidoError`` (409).
        - Número vacío o de más de 30 caracteres, o fecha ausente o anterior al fin del periodo: ``ValidacionError``.
        """
        if self.tiene_cheque():
            raise EstadoInvalidoError("La comisión ya tiene un cheque emitido")
        if not isinstance(fecha_emision, date):
            raise ValidacionError("fechaEmision", "La fecha de emisión es obligatoria")
        if fecha_emision < self._fecha_fin:
            raise ValidacionError("fechaEmision", "La fecha de emisión no puede ser anterior al fin del periodo")
        cheque = Cheque(numero, self._beneficiario.nombre, self.calcular_monto(), fecha_emision)
        self.asociar_cheque(cheque)
        return cheque

    def asociar_cheque(self, cheque: Cheque) -> None:
        """Falla si la comisión ya tiene cheque o si el monto no coincide con el de la comisión."""
        if self.tiene_cheque():
            raise EstadoInvalidoError("La comisión ya tiene un cheque emitido")
        if self.base <= 0:
            raise ReglaNegocioError("La comisión no tiene pagos base")
        if cheque.monto != self.calcular_monto():
            raise ReglaNegocioError("El monto del cheque no coincide con el de la comisión")
        self._cheque = cheque

    def tiene_cheque(self) -> bool:
        return self._cheque is not None

    def __repr__(self) -> str:
        return f"Comision(id={self._id!r}, categoria={self._nombre_categoria!r}, pagos={len(self._pagos_base)})"


# --------------------------------------------------------------------------------------------------
# Números en letras (español) para el cheque
# --------------------------------------------------------------------------------------------------

_UNIDADES = (
    "CERO UNO DOS TRES CUATRO CINCO SEIS SIETE OCHO NUEVE DIEZ ONCE DOCE TRECE CATORCE QUINCE "
    "DIECISÉIS DIECISIETE DIECIOCHO DIECINUEVE VEINTE VEINTIUNO VEINTIDÓS VEINTITRÉS VEINTICUATRO "
    "VEINTICINCO VEINTISÉIS VEINTISIETE VEINTIOCHO VEINTINUEVE"
).split()
_DECENAS = ("", "", "", "TREINTA", "CUARENTA", "CINCUENTA", "SESENTA", "SETENTA", "OCHENTA", "NOVENTA")
_CENTENAS = (
    "",
    "CIENTO",
    "DOSCIENTOS",
    "TRESCIENTOS",
    "CUATROCIENTOS",
    "QUINIENTOS",
    "SEISCIENTOS",
    "SETECIENTOS",
    "OCHOCIENTOS",
    "NOVECIENTOS",
)


def _menor_que_mil(n: int) -> str:
    if n == 100:
        return "CIEN"
    centenas, resto = divmod(n, 100)
    partes = [_CENTENAS[centenas]] if centenas else []
    if resto:
        if resto < 30:
            partes.append(_UNIDADES[resto])
        else:
            decenas, unidades = divmod(resto, 10)
            partes.append(_DECENAS[decenas] + (f" Y {_UNIDADES[unidades]}" if unidades else ""))
    return " ".join(partes)


def _en_letras(n: int) -> str:
    if n == 0:
        return "CERO"
    millones, resto = divmod(n, 1_000_000)
    miles, unidades = divmod(resto, 1000)
    partes = []
    if millones:
        partes.append("UN MILLÓN" if millones == 1 else f"{_apocopar(_en_letras(millones))} MILLONES")
    if miles:
        partes.append("MIL" if miles == 1 else f"{_apocopar(_menor_que_mil(miles))} MIL")
    if unidades:
        partes.append(_menor_que_mil(unidades))
    return " ".join(partes)


def _apocopar(texto: str) -> str:
    """'UNO' pierde la vocal delante de un sustantivo: VEINTIÚN DÓLARES, TREINTA Y UN MIL."""
    if texto.endswith("VEINTIUNO"):
        return texto[: -len("VEINTIUNO")] + "VEINTIÚN"
    if texto.endswith("UNO"):
        return texto[:-1]
    return texto
