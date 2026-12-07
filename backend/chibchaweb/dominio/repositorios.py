"""Interfaces de repositorio y unidad de trabajo (M-02, M-08).

El dominio las define; la persistencia las implementa (``MapeadorX(Mapeador[X], RepositorioX)``)
y los servicios las reciben por constructor.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Generic, TypeVar

from chibchaweb.dominio.cuentas import Cliente, Distribuidor, Empleado, Franquicia, Rol, Usuario
from chibchaweb.dominio.dominios_web import SolicitudDominio
from chibchaweb.dominio.facturacion import Comision
from chibchaweb.dominio.hospedaje import PaqueteHosting, PlanPago, SitioWeb, Suscripcion
from chibchaweb.dominio.migracion import ProcesoMigracion
from chibchaweb.dominio.soporte import NivelServicio, Ticket

T = TypeVar("T")


class Repositorio(ABC, Generic[T]):  # noqa: UP046 - el modelo la define como interfaz plantilla
    """Operaciones comunes de los repositorios; cada ``RepositorioX`` liga ``T`` a su raíz de agregado."""

    @abstractmethod
    def insertar(self, objeto: T) -> int:
        """Guarda un agregado nuevo y devuelve su id."""

    @abstractmethod
    def actualizar(self, objeto: T) -> bool:
        """Guarda los cambios de un agregado; ``False`` si no existe."""

    @abstractmethod
    def buscar_por_id(self, id: int) -> T:
        """Reconstruye el agregado por su id."""

    @abstractmethod
    def buscar_por_filtro(self, filtro: str) -> list[T]:
        """Lista los agregados que coinciden con el filtro."""


class RepositorioUsuario(Repositorio[Usuario]):
    """Agregado Usuario (clientes, empleados y distribuidores). Lo realiza MapeadorUsuario."""

    @abstractmethod
    def buscar_por_identificador_externo(self, identificador: str) -> Usuario | None: ...

    @abstractmethod
    def buscar_por_correo(self, correo: str) -> Usuario | None: ...

    @abstractmethod
    def buscar_distribuidor_por_codigo(self, codigo: str) -> Distribuidor | None: ...

    @abstractmethod
    def buscar_clientes(self, filtro: str) -> list[Cliente]: ...

    @abstractmethod
    def buscar_empleados(self, filtro: str) -> list[Empleado]: ...

    @abstractmethod
    def buscar_distribuidores(self, filtro: str) -> list[Distribuidor]: ...

    @abstractmethod
    def buscar_distribuidores_por_liquidar(self, fecha: date) -> list[Distribuidor]:
        """Distribuidores con liquidación pendiente en la fecha, con sus referidos, suscripciones y pagos."""

    @abstractmethod
    def restaurar(self, contenido: str) -> bool:
        """Reinserta un agregado respaldado en contingencia."""


class RepositorioSuscripcion(Repositorio[Suscripcion]):
    """Agregado Suscripcion (con sitio y pagos). Lo realiza MapeadorSuscripcion."""

    @abstractmethod
    def buscar_por_cobrar(self, fecha: date) -> list[Suscripcion]:
        """Suscripciones con corte cumplido o reintento programado en la fecha."""

    @abstractmethod
    def buscar_sitio(self, id: int) -> SitioWeb: ...

    @abstractmethod
    def restaurar(self, contenido: str) -> bool: ...


class RepositorioComision(Repositorio[Comision]):
    """Agregado Comision (con cheque). Lo realiza MapeadorComision."""

    @abstractmethod
    def restaurar(self, contenido: str) -> bool: ...


class RepositorioSolicitudDominio(Repositorio[SolicitudDominio]):
    """Agregado SolicitudDominio. Lo realiza MapeadorSolicitudDominio."""

    @abstractmethod
    def buscar_por_solicitante(self, id_cliente: int) -> list[SolicitudDominio]: ...

    @abstractmethod
    def restaurar(self, contenido: str) -> bool: ...


class RepositorioTicket(Repositorio[Ticket]):
    """Agregado Ticket (con movimientos). Lo realiza MapeadorTicket."""

    @abstractmethod
    def buscar_creados_el(self, fecha: date) -> list[Ticket]: ...

    @abstractmethod
    def buscar_abiertos(self) -> list[Ticket]: ...

    @abstractmethod
    def buscar_por_reportante(self, id_usuario: int) -> list[Ticket]: ...

    @abstractmethod
    def restaurar(self, contenido: str) -> bool: ...


class RepositorioMigracion(Repositorio[ProcesoMigracion]):
    """Agregado ProcesoMigracion (con su log). Solo usa las operaciones heredadas. Lo realiza MapeadorMigracion."""


class RepositorioCatalogo(ABC):
    """Catálogos de solo lectura (no usa la plantilla). Lo realiza MapeadorCatalogo."""

    @abstractmethod
    def listar_paquetes(self) -> list[PaqueteHosting]: ...

    @abstractmethod
    def buscar_paquete(self, id: int) -> PaqueteHosting: ...

    @abstractmethod
    def listar_planes(self) -> list[PlanPago]: ...

    @abstractmethod
    def buscar_plan(self, id: int) -> PlanPago: ...

    @abstractmethod
    def buscar_franquicia(self, nombre: str) -> Franquicia: ...

    @abstractmethod
    def buscar_rol(self, id: int) -> Rol: ...

    @abstractmethod
    def listar_roles(self) -> list[Rol]: ...

    @abstractmethod
    def buscar_nivel_inicial(self) -> NivelServicio: ...

    @abstractmethod
    def buscar_nivel_siguiente(self, actual: NivelServicio) -> NivelServicio | None: ...


class UnidadDeTrabajo(ABC):
    """Agrupa escrituras en una transacción de todo o nada (la usa la ejecución real de la migración)."""

    @abstractmethod
    def iniciar(self) -> None: ...

    @abstractmethod
    def confirmar(self) -> None: ...

    @abstractmethod
    def revertir(self) -> None: ...
