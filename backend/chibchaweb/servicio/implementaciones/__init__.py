"""Implementaciones ``ServicioXImpl(ServicioX)`` (D-13). Solo dependen del dominio y se arman en el contenedor."""

from chibchaweb.servicio.implementaciones.acceso import ServicioAccesoImpl
from chibchaweb.servicio.implementaciones.clientes import ServicioClientesImpl
from chibchaweb.servicio.implementaciones.comisiones import ServicioComisionesImpl
from chibchaweb.servicio.implementaciones.consultas import ServicioConsultasImpl
from chibchaweb.servicio.implementaciones.contingencia import ServicioContingenciaImpl
from chibchaweb.servicio.implementaciones.distribuidores import ServicioDistribuidoresImpl
from chibchaweb.servicio.implementaciones.dominios import ServicioDominiosImpl
from chibchaweb.servicio.implementaciones.empleados import ServicioEmpleadosImpl
from chibchaweb.servicio.implementaciones.facturacion import ServicioFacturacionImpl
from chibchaweb.servicio.implementaciones.migracion import ServicioMigracionImpl
from chibchaweb.servicio.implementaciones.soporte import ServicioSoporteImpl

__all__ = [
    "ServicioAccesoImpl",
    "ServicioClientesImpl",
    "ServicioComisionesImpl",
    "ServicioConsultasImpl",
    "ServicioContingenciaImpl",
    "ServicioDistribuidoresImpl",
    "ServicioDominiosImpl",
    "ServicioEmpleadosImpl",
    "ServicioFacturacionImpl",
    "ServicioMigracionImpl",
    "ServicioSoporteImpl",
]
