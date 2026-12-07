"""Composition root (D-02): único lugar que conoce todas las capas.

Construye el gestor de contingencia (uno por proceso), los mapeadores, los adaptadores (reales o simulados según
``SIMULAR_EXTERNOS``) y la unidad de trabajo, y con ellos arma los 11 ``ServicioXImpl``.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from functools import lru_cache

import httpx
from django.conf import settings

from chibchaweb.adaptadores.correo import AdaptadorCorreo
from chibchaweb.adaptadores.legado import AdaptadorSistemaLegado
from chibchaweb.adaptadores.oauth import AdaptadorOAuth
from chibchaweb.adaptadores.pagos import AdaptadorProcesadorPagos, AdaptadorValidadorTarjeta
from chibchaweb.adaptadores.registrador import AdaptadorRegistradorDominio
from chibchaweb.adaptadores.simulados import (
    FuenteLegadaSimulada,
    NotificadorConsola,
    PasarelaPagoSimulada,
    ProveedorAutenticacionSimulado,
    RegistradorDominioSimulado,
    ValidadorMedioPagoSimulado,
)
from chibchaweb.dominio.dominios_web import ConstructorXML
from chibchaweb.dominio.errores import ValidacionError
from chibchaweb.dominio.integraciones import (
    FuenteLegada,
    Notificador,
    PasarelaPago,
    ProveedorAutenticacion,
    RegistradorDominio,
    ValidadorMedioPago,
)
from chibchaweb.dominio.migracion import CreadorRegistroLegado
from chibchaweb.dominio.repositorios import (
    RepositorioCatalogo,
    RepositorioComision,
    RepositorioMigracion,
    RepositorioSolicitudDominio,
    RepositorioSuscripcion,
    RepositorioTicket,
    RepositorioUsuario,
    UnidadDeTrabajo,
)
from chibchaweb.dominio.respaldo import (
    AlgoritmoCifrado,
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
    MapeadorMigracion,
    MapeadorSolicitudDominio,
    MapeadorSuscripcion,
    MapeadorTicket,
    MapeadorUsuario,
)
from chibchaweb.persistencia.transacciones import UnidadDeTrabajoBD
from chibchaweb.servicio.implementaciones import (
    ServicioAccesoImpl,
    ServicioClientesImpl,
    ServicioComisionesImpl,
    ServicioConsultasImpl,
    ServicioContingenciaImpl,
    ServicioDistribuidoresImpl,
    ServicioDominiosImpl,
    ServicioEmpleadosImpl,
    ServicioFacturacionImpl,
    ServicioMigracionImpl,
    ServicioSoporteImpl,
)
from chibchaweb.servicio.interfaces import (
    ServicioAcceso,
    ServicioClientes,
    ServicioComisiones,
    ServicioConsultas,
    ServicioContingencia,
    ServicioDistribuidores,
    ServicioDominios,
    ServicioEmpleados,
    ServicioFacturacion,
    ServicioMigracion,
    ServicioSoporte,
)

_SUFIJO_DESCUBRIMIENTO = "/.well-known/openid-configuration"


@dataclass(frozen=True)
class Contenedor:
    """Dependencias ya armadas y los 11 servicios (``servicio_*``)."""

    gestor: GestorContingencia
    algoritmos: tuple[AlgoritmoCifrado, ...]
    usuarios: RepositorioUsuario
    suscripciones: RepositorioSuscripcion
    comisiones: RepositorioComision
    solicitudes: RepositorioSolicitudDominio
    tickets: RepositorioTicket
    migraciones: RepositorioMigracion
    catalogo: RepositorioCatalogo
    unidad_de_trabajo: UnidadDeTrabajo
    proveedor_autenticacion: ProveedorAutenticacion
    validador_medio_pago: ValidadorMedioPago
    pasarela_pago: PasarelaPago
    registrador_dominio: RegistradorDominio
    fuente_legada: FuenteLegada
    notificador: Notificador
    creador_migracion: CreadorRegistroLegado
    servicio_acceso: ServicioAcceso
    servicio_clientes: ServicioClientes
    servicio_empleados: ServicioEmpleados
    servicio_distribuidores: ServicioDistribuidores
    servicio_consultas: ServicioConsultas
    servicio_facturacion: ServicioFacturacion
    servicio_dominios: ServicioDominios
    servicio_comisiones: ServicioComisiones
    servicio_soporte: ServicioSoporte
    servicio_migracion: ServicioMigracion
    servicio_contingencia: ServicioContingencia


def construir_algoritmos() -> tuple[AlgoritmoCifrado, ...]:
    """Los cuatro algoritmos del modelo con la clave ``CLAVE_CIFRADO``."""
    clave = base64.b64decode(settings.CLAVE_CIFRADO)
    return (CifradoAES(clave), CifradoChaCha20(clave), CifradoCamellia(clave), CifradoTwofish(clave))


def construir_gestor(algoritmos: tuple[AlgoritmoCifrado, ...]) -> GestorContingencia:
    """Un solo gestor por proceso: solo el algoritmo activo (``ALGORITMO_CIFRADO``) y el archivo plano."""
    activo = next((a for a in algoritmos if a.nombre().lower() == settings.ALGORITMO_CIFRADO.lower()), None)
    if activo is None:
        raise ValidacionError("algoritmo", f"ALGORITMO_CIFRADO desconocido: {settings.ALGORITMO_CIFRADO!r}")
    return GestorContingencia(activo, ArchivoPlano(settings.RUTA_RESPALDO))


def _construir_adaptadores() -> tuple[
    ProveedorAutenticacion, ValidadorMedioPago, PasarelaPago, RegistradorDominio, FuenteLegada, Notificador
]:
    if settings.SIMULAR_EXTERNOS:
        return (
            ProveedorAutenticacionSimulado(),
            ValidadorMedioPagoSimulado(),
            PasarelaPagoSimulada(),
            RegistradorDominioSimulado(),
            FuenteLegadaSimulada(),
            NotificadorConsola(),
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
        AdaptadorRegistradorDominio(settings.URL_REGISTRADOR_DOMINIOS, httpx.Client(timeout=10.0)),
        AdaptadorSistemaLegado(settings.ORIGEN_DATOS_LEGADO),
        AdaptadorCorreo(f"{settings.SMTP_HOST}:{settings.SMTP_PUERTO}", settings.SMTP_REMITENTE),
    )


@lru_cache
def contenedor() -> Contenedor:
    """Devuelve el contenedor único del proceso. Armarlo no necesita la BD (RT04)."""
    algoritmos = construir_algoritmos()
    gestor = construir_gestor(algoritmos)
    catalogo = MapeadorCatalogo()
    creador = CreadorRegistroLegado(catalogo)
    proveedor, validador, pasarela, registrador, fuente, notificador = _construir_adaptadores()
    usuarios = MapeadorUsuario(gestor)
    suscripciones = MapeadorSuscripcion(gestor)
    comisiones = MapeadorComision(gestor)
    solicitudes = MapeadorSolicitudDominio(gestor)
    tickets = MapeadorTicket(gestor)
    migraciones = MapeadorMigracion(gestor, creador)
    unidad = UnidadDeTrabajoBD()
    return Contenedor(
        gestor=gestor,
        algoritmos=algoritmos,
        usuarios=usuarios,
        suscripciones=suscripciones,
        comisiones=comisiones,
        solicitudes=solicitudes,
        tickets=tickets,
        migraciones=migraciones,
        catalogo=catalogo,
        unidad_de_trabajo=unidad,
        proveedor_autenticacion=proveedor,
        validador_medio_pago=validador,
        pasarela_pago=pasarela,
        registrador_dominio=registrador,
        fuente_legada=fuente,
        notificador=notificador,
        creador_migracion=creador,
        servicio_acceso=ServicioAccesoImpl(proveedor, validador, usuarios, catalogo, suscripciones),
        servicio_clientes=ServicioClientesImpl(validador, usuarios, catalogo, suscripciones),
        servicio_empleados=ServicioEmpleadosImpl(usuarios, catalogo),
        servicio_distribuidores=ServicioDistribuidoresImpl(usuarios),
        servicio_consultas=ServicioConsultasImpl(usuarios, tickets),
        servicio_facturacion=ServicioFacturacionImpl(pasarela, suscripciones, notificador),
        servicio_dominios=ServicioDominiosImpl(ConstructorXML(), registrador, solicitudes, usuarios),
        servicio_comisiones=ServicioComisionesImpl(comisiones, usuarios, notificador, settings.CORREO_ADMINISTRADOR),
        servicio_soporte=ServicioSoporteImpl(tickets, usuarios, catalogo),
        servicio_migracion=ServicioMigracionImpl(
            fuente, creador, migraciones, usuarios, suscripciones, catalogo, unidad
        ),
        servicio_contingencia=ServicioContingenciaImpl(
            gestor, algoritmos, usuarios, suscripciones, comisiones, solicitudes, tickets, unidad
        ),
    )
