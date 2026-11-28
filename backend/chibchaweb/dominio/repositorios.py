"""Interfaces de repositorio y unidad de trabajo (D-01, P-01, P-04, P-05).

El dominio las define; la persistencia las implementa (``MapeadorX(Mapeador[X], RepositorioX)``)
y los servicios las reciben por constructor.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from chibchaweb.dominio.cuentas import Cliente, Distribuidor, Empleado, Franquicia, Rol, Usuario
    from chibchaweb.dominio.facturacion import Comision, Pago, ResultadoRenovacion
    from chibchaweb.dominio.hospedaje import PaqueteHosting, PlanPago, SitioWeb, Suscripcion
    from chibchaweb.dominio.soporte import NivelServicio, Ticket


class RepositorioUsuario(ABC):
    """Agregado Usuario. Lo implementa MapeadorUsuario."""

    @abstractmethod
    def insertar(self, objeto: Usuario) -> int: ...

    @abstractmethod
    def actualizar(self, objeto: Usuario) -> None: ...

    @abstractmethod
    def buscar_por_id(self, id: int) -> Usuario: ...

    @abstractmethod
    def buscar_por_filtro(self, filtro: str) -> list[Usuario]: ...

    @abstractmethod
    def buscar_por_identificador_externo(self, identificador: str) -> Usuario | None: ...

    @abstractmethod
    def buscar_distribuidor_por_codigo(self, codigo: str) -> Distribuidor | None: ...

    @abstractmethod
    def inactivar(self, id: int) -> None: ...

    @abstractmethod
    def buscar_por_correo(self, correo: str) -> Usuario | None: ...

    @abstractmethod
    def buscar_clientes(self, filtro: str) -> list[Cliente]: ...

    @abstractmethod
    def buscar_empleados(self, filtro: str) -> list[Empleado]: ...

    @abstractmethod
    def buscar_distribuidores(self, filtro: str) -> list[Distribuidor]: ...

    @abstractmethod
    def restaurar(self, contenido: str) -> None: ...


class RepositorioSuscripcion(ABC):
    """Agregado Suscripcion (con sitio y pagos). Lo implementa MapeadorSuscripcion."""

    @abstractmethod
    def insertar(self, objeto: Suscripcion) -> int: ...

    @abstractmethod
    def actualizar(self, objeto: Suscripcion) -> None: ...

    @abstractmethod
    def buscar_por_id(self, id: int) -> Suscripcion: ...

    @abstractmethod
    def buscar_por_filtro(self, filtro: str) -> list[Suscripcion]: ...

    @abstractmethod
    def buscar_vencidas(self, fecha: date) -> list[Suscripcion]: ...

    @abstractmethod
    def registrar_pago(self, pago: Pago) -> None: ...

    @abstractmethod
    def buscar_pagos_para_comision(self, distribuidor: Distribuidor, inicio: date, fin: date) -> list[Pago]: ...

    @abstractmethod
    def buscar_sitio(self, id: int) -> SitioWeb: ...

    @abstractmethod
    def contratar_hosting(
        self, id_cliente: int, subdominio: str, plataforma: str, id_paquete: int, id_plan: int, referencia: str | None
    ) -> None:
        """RF-07: ``CALL pr_contratar_hosting``. ``referencia`` ``None`` significa cobro rechazado (la BD aborta).

        Las reglas de la BD (cliente inactivo, tarjeta vencida, subdominio repetido, cobro rechazado) se traducen
        a ``ReglaNegocioError`` con el mensaje de PostgreSQL.
        """

    @abstractmethod
    def registrar_renovacion(self, id_suscripcion: int, referencia: str | None, fecha: date) -> ResultadoRenovacion:
        """RF-08: ``CALL pr_registrar_renovacion``, en su propia transacción. Devuelve el resultado de la BD."""

    @abstractmethod
    def restaurar(self, contenido: str) -> None: ...


class RepositorioComision(ABC):
    """Agregado Comision (con cheque). Lo implementa MapeadorComision."""

    @abstractmethod
    def insertar(self, objeto: Comision) -> int: ...

    @abstractmethod
    def actualizar(self, objeto: Comision) -> None: ...

    @abstractmethod
    def buscar_por_id(self, id: int) -> Comision: ...

    @abstractmethod
    def buscar_por_filtro(self, filtro: str) -> list[Comision]: ...

    @abstractmethod
    def registrar_cheque(self, comision: Comision) -> None: ...

    @abstractmethod
    def calcular_mes(self, mes: date) -> int:
        """RF-09: ``CALL pr_calcular_comisiones(mes)`` (``mes`` es el día 1) y devuelve cuántas comisiones tiene
        ese mes después de la llamada. Los errores de la BD se traducen a ``ReglaNegocioError``."""

    @abstractmethod
    def listar_por_mes(self, mes: date | None) -> list[Comision]:
        """Comisiones (con su base y cheque) de un mes o de todos; mes descendente y nombre del distribuidor."""

    @abstractmethod
    def listar_por_distribuidor(self, id_distribuidor: int) -> list[Comision]:
        """Comisiones de un distribuidor (con su base y cheque), mes descendente."""

    @abstractmethod
    def restaurar(self, contenido: str) -> None: ...


class RepositorioTicket(ABC):
    """Agregado Ticket (con movimientos). Lo implementa MapeadorTicket."""

    @abstractmethod
    def insertar(self, objeto: Ticket) -> int: ...

    @abstractmethod
    def actualizar(self, objeto: Ticket) -> None: ...

    @abstractmethod
    def buscar_por_id(self, id: int) -> Ticket: ...

    @abstractmethod
    def buscar_por_filtro(self, filtro: str) -> list[Ticket]: ...

    @abstractmethod
    def buscar_creados_el(self, fecha: date) -> list[Ticket]: ...

    @abstractmethod
    def buscar_abiertos(self) -> list[Ticket]: ...

    @abstractmethod
    def buscar_por_reportante(self, id_usuario: int) -> list[Ticket]: ...

    @abstractmethod
    def buscar_bandeja(self, orden_nivel: int) -> list[Ticket]:
        """RF-13: tickets ABIERTO o ESCALADO cuyo nivel actual tiene ese ``orden``, del más antiguo al más nuevo."""

    @abstractmethod
    def escalar(self, id_ticket: int, id_empleado: int, motivo: str) -> None:
        """RF-14: ``CALL pr_escalar_ticket``. Los errores de la BD se traducen a ``ReglaNegocioError``."""


class RepositorioCatalogo(ABC):
    """Catálogos de solo lectura. Lo implementa MapeadorCatalogo."""

    @abstractmethod
    def listar_paquetes(self) -> list[PaqueteHosting]: ...

    @abstractmethod
    def buscar_paquete(self, id: int) -> PaqueteHosting: ...

    @abstractmethod
    def listar_planes(self) -> list[PlanPago]: ...

    @abstractmethod
    def buscar_plan(self, id: int) -> PlanPago: ...

    @abstractmethod
    def listar_franquicias(self) -> list[Franquicia]: ...

    @abstractmethod
    def buscar_franquicia(self, nombre: str) -> Franquicia: ...

    @abstractmethod
    def buscar_rol(self, id: int) -> Rol: ...

    @abstractmethod
    def buscar_nivel_inicial(self) -> NivelServicio: ...

    @abstractmethod
    def buscar_nivel_siguiente(self, actual: NivelServicio) -> NivelServicio | None: ...

    @abstractmethod
    def listar_roles(self) -> list[Rol]: ...


class UnidadDeTrabajo(ABC):
    """Agrupa escrituras en una transacción todo o nada (RN-27)."""

    @abstractmethod
    def iniciar(self) -> None: ...

    @abstractmethod
    def confirmar(self) -> None: ...

    @abstractmethod
    def revertir(self) -> None: ...
