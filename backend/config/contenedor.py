"""Composition root (D-02): único lugar que conoce todas las capas.

Construye el gestor de contingencia (uno por proceso), los mapeadores, los adaptadores (reales o simulados según
``SIMULAR_EXTERNOS``) y la unidad de trabajo, y con ellos arma los 11 ``ServicioXImpl``.
"""

from __future__ import annotations

import base64
import logging
import secrets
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
_CABECERA_RESPALDO = "#ALGORITMO "  # primera línea del archivo; la define GestorContingencia
_registro = logging.getLogger(__name__)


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


def _algoritmo_de_la_cabecera(algoritmos: tuple[AlgoritmoCifrado, ...], medio: ArchivoPlano) -> AlgoritmoCifrado | None:
    """Algoritmo con que está cifrado el respaldo (``#ALGORITMO <nombre>``, D-22 (4)); ``None`` si no hay pendientes."""
    try:
        lineas = medio.leer_pendientes()
    except OSError:  # archivo ilegible: el respaldo no se podría usar de todos modos
        _registro.warning("No se pudo leer el archivo de respaldo al arrancar; se escoge un algoritmo al azar")
        return None
    if len(lineas) < 2 or not lineas[0].startswith(_CABECERA_RESPALDO):
        return None
    nombre = lineas[0][len(_CABECERA_RESPALDO) :].strip().lower()
    return next((a for a in algoritmos if a.nombre().lower() == nombre), None)


def construir_gestor(algoritmos: tuple[AlgoritmoCifrado, ...]) -> GestorContingencia:
    """Un solo gestor por proceso (D-26 (2)).

    Con pendientes en el archivo arranca con el algoritmo de su cabecera; si no, con uno al azar.
    """
    medio = ArchivoPlano(settings.RUTA_RESPALDO)
    activo = _algoritmo_de_la_cabecera(algoritmos, medio) or secrets.choice(algoritmos)
    return GestorContingencia(activo, medio)


def rotar_algoritmo() -> None:
    """Después de cada evento respaldado (D-26 (2)): escoge al azar otro algoritmo y lo activa.

    Pasa por ``ServicioContingencia.cambiar_algoritmo_cifrado``, que vuelve a cifrar los pendientes. Si no se puede,
    el respaldo y el algoritmo activo quedan como estaban y se sigue con el mismo.
    """
    c = contenedor()
    otros = [a.nombre() for a in c.algoritmos if a.nombre() != c.gestor.algoritmo.nombre()]
    if not otros:
        return
    resultado = c.servicio_contingencia.cambiar_algoritmo_cifrado(secrets.choice(otros))
    if not resultado.exito:
        _registro.warning("No se rotó el algoritmo de cifrado: %s", resultado.mensaje)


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
