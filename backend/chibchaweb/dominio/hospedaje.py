"""Hospedaje (DC-MDO-01): paquetes, planes, sitios y suscripciones."""

from __future__ import annotations

import enum
import re
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from chibchaweb.dominio._comun import (
    a_decimal,
    hoy,
    misma_entidad,
    propiedad_id,
    redondear,
    sumar_meses,
    texto_obligatorio,
)
from chibchaweb.dominio.errores import EstadoInvalidoError, ReglaNegocioError, ValidacionError
from chibchaweb.dominio.facturacion import EstadoPago, Pago

if TYPE_CHECKING:
    from chibchaweb.dominio.cuentas import Cliente
    from chibchaweb.dominio.integraciones import PasarelaPago

_ETIQUETA = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_PATRON_NOMBRE_HOST = re.compile(rf"^{_ETIQUETA}(?:\.{_ETIQUETA})+$")


_REINTENTOS = 3  # RN-18: tres reintentos; el cuarto fallo suspende
_DIAS_ENTRE_INTENTOS = 3


class Plataforma(enum.Enum):
    """Plataformas de hospedaje ofrecidas."""

    WINDOWS = "WINDOWS"
    UNIX = "UNIX"


class EstadoSuscripcion(enum.Enum):
    """Estados de una suscripción según la política de cobro (RN-20)."""

    ACTIVA = "ACTIVA"
    EN_MORA = "EN_MORA"
    SUSPENDIDA = "SUSPENDIDA"
    CANCELADA = "CANCELADA"


class PlanPago:
    """Plan de pago con su duración y descuento por compromiso."""

    id = propiedad_id()

    def __init__(self, nombre: str, meses: int, descuento: Decimal, id: int | None = None):
        self._id = id
        self._nombre = texto_obligatorio(nombre, "nombre", 40)
        if not isinstance(meses, int) or isinstance(meses, bool) or meses < 1:
            raise ValidacionError("meses", "Los meses del plan deben ser un entero positivo")
        self._meses = meses
        self._descuento = a_decimal(descuento, "descuento")
        if not Decimal("0") <= self._descuento <= Decimal("1"):
            raise ValidacionError("descuento", "El descuento debe estar entre 0 y 1")

    @property
    def nombre(self) -> str:
        return self._nombre

    @property
    def meses(self) -> int:
        return self._meses

    @property
    def descuento(self) -> Decimal:
        return self._descuento

    def aplicar_descuento(self, monto: Decimal) -> Decimal:
        """Monto × (1 − descuento), redondeado a 2 decimales HALF_UP."""
        return redondear(a_decimal(monto, "monto") * (Decimal("1") - self._descuento))

    def __repr__(self) -> str:
        return f"PlanPago(id={self._id!r}, nombre={self._nombre!r})"


class PaqueteHosting:
    """Paquete de hospedaje con su tarifa mensual en USD."""

    id = propiedad_id()

    def __init__(self, nombre: str, tarifa_mensual: Decimal, descripcion: str = "", id: int | None = None):
        self._id = id
        self._nombre = texto_obligatorio(nombre, "nombre", 40)
        self._tarifa_mensual = a_decimal(tarifa_mensual, "tarifaMensual")
        if self._tarifa_mensual <= 0:
            raise ValidacionError("tarifaMensual", "La tarifa mensual debe ser mayor que cero")
        self._descripcion = descripcion or ""

    @property
    def nombre(self) -> str:
        return self._nombre

    @property
    def tarifa_mensual(self) -> Decimal:
        return self._tarifa_mensual

    @property
    def descripcion(self) -> str:
        return self._descripcion

    def calcular_monto(self, plan: PlanPago) -> Decimal:
        """RN-01: tarifaMensual × meses × (1 − descuento), redondeado HALF_UP a 2 decimales."""
        return plan.aplicar_descuento(self._tarifa_mensual * plan.meses)

    def __repr__(self) -> str:
        return f"PaqueteHosting(id={self._id!r}, nombre={self._nombre!r})"


class SitioWeb:
    """Sitio hospedado: subdominio asignado al registrarse y plataforma (RN-12)."""

    id = propiedad_id()

    def __init__(self, subdominio: str, plataforma: Plataforma, id: int | None = None):
        self._id = id
        self._subdominio = self._validar_subdominio(subdominio)
        self._plataforma = self._validar_plataforma(plataforma)

    @staticmethod
    def _validar_subdominio(subdominio: str) -> str:
        valor = (subdominio or "").strip().lower()
        if len(valor) > 120 or not _PATRON_NOMBRE_HOST.match(valor):
            raise ValidacionError("sitio", "El subdominio no es un nombre de host válido")
        return valor

    @staticmethod
    def _validar_plataforma(plataforma: Plataforma) -> Plataforma:
        if not isinstance(plataforma, Plataforma):
            raise ValidacionError("plataforma", "La plataforma debe ser WINDOWS o UNIX")
        return plataforma

    @property
    def subdominio(self) -> str:
        return self._subdominio

    # El modelo no tiene operaciones de edición del sitio y CU-CLI-03 lo edita (ver el informe de la fase A).
    @subdominio.setter
    def subdominio(self, valor: str) -> None:
        self._subdominio = self._validar_subdominio(valor)

    @property
    def plataforma(self) -> Plataforma:
        return self._plataforma

    @plataforma.setter
    def plataforma(self, valor: Plataforma) -> None:
        self._plataforma = self._validar_plataforma(valor)

    def __repr__(self) -> str:
        return f"SitioWeb(id={self._id!r}, subdominio={self._subdominio!r})"


class Suscripcion:
    """Contrato de hospedaje: une sitio, paquete y plan, y lleva el ciclo de cobro con su política de reintentos."""

    id = propiedad_id()

    def __init__(
        self,
        titular: Cliente,
        sitio: SitioWeb,
        paquete: PaqueteHosting,
        plan: PlanPago,
        fecha_inicio: date,
        id: int | None = None,
        fecha_corte: date | None = None,
        pagos: list[Pago] | None = None,
        estado: EstadoSuscripcion = EstadoSuscripcion.ACTIVA,
        intentos_fallidos: int = 0,
        fecha_proximo_intento: date | None = None,
    ):
        for campo, valor in (("titular", titular), ("sitio", sitio), ("paquete", paquete), ("plan", plan)):
            if valor is None:
                raise ValidacionError(campo, f"El campo {campo} es obligatorio")
        if not isinstance(fecha_inicio, date):
            raise ValidacionError("fechaInicio", "La fecha de inicio es obligatoria")
        if not isinstance(estado, EstadoSuscripcion):
            raise ValidacionError("estado", "Estado de suscripción inválido")
        if not isinstance(intentos_fallidos, int) or not 0 <= intentos_fallidos <= _REINTENTOS + 1:
            raise ValidacionError("intentosFallidos", "Los intentos fallidos van de 0 a 4")
        if estado is EstadoSuscripcion.EN_MORA and fecha_proximo_intento is None:
            raise ValidacionError("fechaProximoIntento", "Una suscripción en mora necesita la fecha del reintento")
        self._id = id
        self._titular = titular
        self._sitio = sitio
        self._paquete = paquete
        self._plan = plan
        self._fecha_inicio = fecha_inicio
        self._fecha_corte = fecha_corte or fecha_inicio  # RN-19
        if self._fecha_corte < self._fecha_inicio:
            raise ValidacionError("fechaCorte", "La fecha de corte no puede ser anterior al inicio")
        self._pagos: list[Pago] = list(pagos or [])
        self._estado = estado
        self._intentos_fallidos = intentos_fallidos
        self._fecha_proximo_intento = fecha_proximo_intento

    @property
    def fecha_inicio(self) -> date:
        return self._fecha_inicio

    @property
    def fecha_corte(self) -> date:
        return self._fecha_corte

    @property
    def titular(self) -> Cliente:
        return self._titular

    @property
    def sitio(self) -> SitioWeb:
        return self._sitio

    @property
    def paquete(self) -> PaqueteHosting:
        return self._paquete

    @property
    def plan(self) -> PlanPago:
        return self._plan

    @property
    def pagos(self) -> tuple[Pago, ...]:
        return tuple(self._pagos)

    @property
    def estado(self) -> EstadoSuscripcion:
        return self._estado

    @property
    def intentos_fallidos(self) -> int:
        return self._intentos_fallidos

    @property
    def fecha_proximo_intento(self) -> date | None:
        return self._fecha_proximo_intento

    def monto_del_periodo(self) -> Decimal:
        return self._paquete.calcular_monto(self._plan)

    def requiere_cobro(self, fecha: date) -> bool:
        """RN-17: ACTIVA con corte cumplido, o EN_MORA con el reintento programado para la fecha."""
        if self._estado is EstadoSuscripcion.ACTIVA:
            return self._fecha_corte <= fecha
        if self._estado is EstadoSuscripcion.EN_MORA:
            return self._fecha_proximo_intento is not None and self._fecha_proximo_intento <= fecha
        return False

    def avanzar_corte(self) -> None:
        """Suma ``plan.meses`` a la fecha de corte tras un cobro exitoso (RN-18)."""
        self._fecha_corte = sumar_meses(self._fecha_corte, self._plan.meses, self._fecha_inicio.day)

    def cambiar_paquete(self, nuevo: PaqueteHosting) -> bool:
        """``False`` si está suspendida o cancelada, o si es el mismo paquete (aplica desde el próximo corte, RN-14)."""
        if not self._admite_cambios() or nuevo is None or _mismo(nuevo, self._paquete):
            return False
        self._paquete = nuevo
        return True

    def cambiar_plan(self, nuevo: PlanPago) -> bool:
        """``False`` en los mismos casos que ``cambiar_paquete``."""
        if not self._admite_cambios() or nuevo is None or _mismo(nuevo, self._plan):
            return False
        self._plan = nuevo
        return True

    def agregar_pago(self, pago: Pago) -> None:
        if pago.suscripcion is not self and not misma_entidad(pago.suscripcion, self):
            raise ReglaNegocioError("El pago corresponde a otra suscripción")
        if not any(p is pago or misma_entidad(p, pago) for p in self._pagos):
            self._pagos.append(pago)

    def suspender(self) -> bool:
        """Pasa a SUSPENDIDA al agotar los reintentos; ``False`` si ya estaba suspendida o cancelada (RN-20)."""
        if self._estado in (EstadoSuscripcion.SUSPENDIDA, EstadoSuscripcion.CANCELADA):
            return False
        self._estado = EstadoSuscripcion.SUSPENDIDA
        self._fecha_proximo_intento = None
        return True

    def cancelar(self) -> bool:
        """Pasa a CANCELADA por baja voluntaria; ``False`` si ya estaba cancelada (RN-20)."""
        if self._estado is EstadoSuscripcion.CANCELADA:
            return False
        self._estado = EstadoSuscripcion.CANCELADA
        self._fecha_proximo_intento = None
        return True

    def cobrar(self, pasarela: PasarelaPago) -> Pago:
        """RN-18: cobra el periodo y crea el Pago.

        Éxito: reinicia los intentos, vuelve a ACTIVA y avanza el corte. Fallo: suma un intento, queda EN_MORA y
        programa el siguiente a tres días; el cuarto fallo suspende (el aviso al cliente lo hace el servicio).
        """
        if self._estado not in (EstadoSuscripcion.ACTIVA, EstadoSuscripcion.EN_MORA):
            raise EstadoInvalidoError("Solo se cobra una suscripción activa o en mora")
        monto = self.monto_del_periodo()
        medio = self._titular.medio_pago
        referencia = ""
        if medio.esta_vigente():
            try:
                referencia = (pasarela.cobrar(medio, monto) or "").strip()
            except Exception:  # falla del procesador: el cargo no se completó
                referencia = ""
        if referencia:
            pago = Pago(monto, EstadoPago.EXITOSO, self, referencia_franquicia=referencia)
            self.agregar_pago(pago)
            self._intentos_fallidos = 0
            self._fecha_proximo_intento = None
            self._estado = EstadoSuscripcion.ACTIVA
            self.avanzar_corte()
            return pago
        pago = Pago(monto, EstadoPago.FALLIDO, self)
        self.agregar_pago(pago)
        self._intentos_fallidos += 1
        if self._intentos_fallidos > _REINTENTOS:
            self.suspender()
        else:
            self._estado = EstadoSuscripcion.EN_MORA
            self._fecha_proximo_intento = hoy() + timedelta(days=_DIAS_ENTRE_INTENTOS)
        return pago

    def _admite_cambios(self) -> bool:
        return self._estado not in (EstadoSuscripcion.SUSPENDIDA, EstadoSuscripcion.CANCELADA)

    def __repr__(self) -> str:
        return f"Suscripcion(id={self._id!r}, corte={self._fecha_corte.isoformat()}, estado={self._estado.value})"


def _mismo(a: PaqueteHosting | PlanPago, b: PaqueteHosting | PlanPago) -> bool:
    """Mismo elemento del catálogo: el mismo objeto, el mismo id o (sin ids) el mismo nombre."""
    return a is b or misma_entidad(a, b) or (a.id is None and b.id is None and a.nombre == b.nombre)
