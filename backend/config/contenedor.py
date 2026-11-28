"""Composition root (D-02): único lugar que conoce todas las capas.

Construye el gestor de contingencia (uno por proceso), los mapeadores, los adaptadores (reales o simulados según
``SIMULAR_EXTERNOS``) y la unidad de trabajo. Los 9 ``Servicio*`` se arman en ``contenedor()`` con esas dependencias.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from functools import lru_cache

import httpx
from django.conf import settings

from chibchaweb.adaptadores.oauth import AdaptadorOAuth
from chibchaweb.adaptadores.pagos import AdaptadorProcesadorPagos, AdaptadorValidadorTarjeta
from chibchaweb.adaptadores.simulados import (
    PasarelaPagoSimulada,
    ProveedorAutenticacionSimulado,
    ValidadorMedioPagoSimulado,
)
from chibchaweb.dominio.integraciones import (
    PasarelaPago,
    ProveedorAutenticacion,
    ValidadorMedioPago,
)
from chibchaweb.dominio.repositorios import (
    RepositorioCatalogo,
    RepositorioComision,
    RepositorioSuscripcion,
    RepositorioTicket,
    RepositorioUsuario,
    UnidadDeTrabajo,
)
from chibchaweb.dominio.respaldo import (
    ArchivoPlano,
    CifradoAES,
    CifradoCamellia,
    CifradoChaCha20,
    CifradoTwofish,
    GestorContingencia,
)
from chibchaweb.persistencia.mapeadores import (
    MapeadorCatalogo,
    MapeadorComision,
    MapeadorSuscripcion,
    MapeadorTicket,
    MapeadorUsuario,
)
from chibchaweb.persistencia.transacciones import UnidadDeTrabajoDjango
from chibchaweb.servicio.servicios import (
    ServicioAcceso,
    ServicioClientes,
    ServicioComisiones,
    ServicioConsultas,
    ServicioContingencia,
    ServicioDistribuidores,
    ServicioEmpleados,
    ServicioFacturacion,
    ServicioSoporte,
)

_SUFIJO_DESCUBRIMIENTO = "/.well-known/openid-configuration"


@dataclass(frozen=True)
class Contenedor:
    """Dependencias ya armadas y los 9 servicios (``servicio_*``)."""

    gestor: GestorContingencia
    usuarios: RepositorioUsuario
    suscripciones: RepositorioSuscripcion
    comisiones: RepositorioComision
    tickets: RepositorioTicket
    catalogo: RepositorioCatalogo
    unidad_de_trabajo: UnidadDeTrabajo
    proveedor_autenticacion: ProveedorAutenticacion
    validador_medio_pago: ValidadorMedioPago
    pasarela_pago: PasarelaPago
    servicio_acceso: ServicioAcceso
    servicio_clientes: ServicioClientes
    servicio_empleados: ServicioEmpleados
    servicio_distribuidores: ServicioDistribuidores
    servicio_consultas: ServicioConsultas
    servicio_facturacion: ServicioFacturacion
    servicio_comisiones: ServicioComisiones
    servicio_soporte: ServicioSoporte
    servicio_contingencia: ServicioContingencia


def construir_gestor() -> GestorContingencia:
    """Un solo gestor por proceso: algoritmo según ``ALGORITMO_CIFRADO``, clave ``CLAVE_CIFRADO``."""
    clave = base64.b64decode(settings.CLAVE_CIFRADO)
    algoritmos = [CifradoAES(clave), CifradoChaCha20(clave), CifradoCamellia(clave), CifradoTwofish(clave)]
    return GestorContingencia(algoritmos, settings.ALGORITMO_CIFRADO, ArchivoPlano(settings.RUTA_RESPALDO))


def _construir_adaptadores() -> tuple[ProveedorAutenticacion, ValidadorMedioPago, PasarelaPago]:
    if settings.SIMULAR_EXTERNOS:
        return (
            ProveedorAutenticacionSimulado(),
            ValidadorMedioPagoSimulado(),
            PasarelaPagoSimulada(),
        )
    return (
        AdaptadorOAuth(
            settings.OIDC_DISCOVERY_URL.removesuffix(_SUFIJO_DESCUBRIMIENTO),
            settings.OIDC_CLIENT_ID,
            settings.OIDC_CLIENT_SECRET,
            settings.OIDC_REDIRECT_URI,
        ),
        AdaptadorValidadorTarjeta(settings.URL_VALIDADOR_TARJETA, httpx.Client(timeout=10.0)),
        AdaptadorProcesadorPagos(settings.URL_PROCESADOR_PAGOS, settings.CODIGO_COMERCIO, httpx.Client(timeout=10.0)),
    )


@lru_cache
def contenedor() -> Contenedor:
    """Devuelve el contenedor único del proceso."""
    gestor = construir_gestor()
    catalogo = MapeadorCatalogo()
    proveedor, validador, pasarela = _construir_adaptadores()
    usuarios = MapeadorUsuario(gestor)
    suscripciones = MapeadorSuscripcion(gestor)
    comisiones = MapeadorComision(gestor)
    tickets = MapeadorTicket(gestor)
    unidad = UnidadDeTrabajoDjango()
    consultas = ServicioConsultas(usuarios, tickets)
    return Contenedor(
        gestor=gestor,
        usuarios=usuarios,
        suscripciones=suscripciones,
        comisiones=comisiones,
        tickets=tickets,
        catalogo=catalogo,
        unidad_de_trabajo=unidad,
        proveedor_autenticacion=proveedor,
        validador_medio_pago=validador,
        pasarela_pago=pasarela,
        servicio_acceso=ServicioAcceso(proveedor, validador, pasarela, usuarios, catalogo, suscripciones),
        servicio_clientes=ServicioClientes(validador, pasarela, usuarios, catalogo, suscripciones),
        servicio_empleados=ServicioEmpleados(usuarios, catalogo),
        servicio_distribuidores=ServicioDistribuidores(usuarios),
        servicio_consultas=consultas,
        servicio_facturacion=ServicioFacturacion(pasarela, suscripciones),
        servicio_comisiones=ServicioComisiones(comisiones),
        servicio_soporte=ServicioSoporte(consultas, usuarios, tickets, catalogo, suscripciones),
        servicio_contingencia=ServicioContingencia(gestor, usuarios, suscripciones, comisiones, unidad),
    )
