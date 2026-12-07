"""Servicios armados con repositorios en memoria y adaptadores falsos (sin BD)."""

from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from chibchaweb.dominio.cuentas import Cliente, Direccion, Distribuidor, Empleado, TarjetaCredito
from chibchaweb.dominio.dominios_web import ConstructorXML
from chibchaweb.dominio.facturacion import EstadoPago, Pago
from chibchaweb.dominio.hospedaje import Plataforma, SitioWeb, Suscripcion
from chibchaweb.dominio.migracion import CreadorRegistroLegado
from chibchaweb.dominio.respaldo import ArchivoPlano, CifradoAES, CifradoChaCha20, GestorContingencia
from chibchaweb.servicio.dto import DatosCuenta, DatosPago, DatosPerfil, DatosRegistro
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
from tests.falsos import (
    FuenteLegadaFalsa,
    NotificadorFalso,
    PasarelaPagoFalsa,
    ProveedorAutenticacionFalso,
    RegistradorDominioFalso,
    RepositorioCatalogoEnMemoria,
    RepositorioComisionEnMemoria,
    RepositorioMigracionEnMemoria,
    RepositorioSolicitudDominioEnMemoria,
    RepositorioSuscripcionEnMemoria,
    RepositorioTicketEnMemoria,
    RepositorioUsuarioEnMemoria,
    UnidadDeTrabajoEnMemoria,
    ValidadorMedioPagoFalso,
)

CLAVE = b"0" * 32
BOGOTA = ZoneInfo("America/Bogota")
HOY = date(2026, 12, 1)


class Mundo:
    """Todo el sistema en memoria. Los servicios se arman una sola vez con los mismos repositorios."""

    def __init__(self, tmp_path):
        self.catalogo = RepositorioCatalogoEnMemoria()
        self.usuarios = RepositorioUsuarioEnMemoria()
        self.suscripciones = RepositorioSuscripcionEnMemoria()
        self.comisiones = RepositorioComisionEnMemoria()
        self.solicitudes = RepositorioSolicitudDominioEnMemoria()
        self.tickets = RepositorioTicketEnMemoria()
        self.migraciones = RepositorioMigracionEnMemoria()
        self.unidad = UnidadDeTrabajoEnMemoria()
        self.validador = ValidadorMedioPagoFalso()
        self.pasarela = PasarelaPagoFalsa()
        self.registrador = RegistradorDominioFalso()
        self.notificador = NotificadorFalso()
        self.fuente = FuenteLegadaFalsa()
        self.algoritmos = (CifradoAES(CLAVE), CifradoChaCha20(CLAVE))
        self.gestor = GestorContingencia(self.algoritmos[0], ArchivoPlano(str(tmp_path / "respaldo.log")))
        creador = CreadorRegistroLegado(self.catalogo)
        self.acceso = ServicioAccesoImpl(
            ProveedorAutenticacionFalso(), self.validador, self.usuarios, self.catalogo, self.suscripciones
        )
        self.clientes = ServicioClientesImpl(self.validador, self.usuarios, self.catalogo, self.suscripciones)
        self.empleados = ServicioEmpleadosImpl(self.usuarios, self.catalogo)
        self.distribuidores = ServicioDistribuidoresImpl(self.usuarios)
        self.consultas = ServicioConsultasImpl(self.usuarios, self.tickets)
        self.facturacion = ServicioFacturacionImpl(self.pasarela, self.suscripciones, self.notificador)
        self.dominios = ServicioDominiosImpl(ConstructorXML(), self.registrador, self.solicitudes, self.usuarios)
        self.comisiones_servicio = ServicioComisionesImpl(
            self.comisiones, self.usuarios, self.notificador, "admin@chibchaweb.co"
        )
        self.soporte = ServicioSoporteImpl(self.tickets, self.usuarios, self.catalogo)
        self.migracion = ServicioMigracionImpl(
            self.fuente, creador, self.migraciones, self.usuarios, self.suscripciones, self.catalogo, self.unidad
        )
        self.contingencia = ServicioContingenciaImpl(
            self.gestor,
            self.algoritmos,
            self.usuarios,
            self.suscripciones,
            self.comisiones,
            self.solicitudes,
            self.tickets,
            self.unidad,
        )

    # --- datos de apoyo -----------------------------------------------------------------------
    def empleado(self, id_rol: int, correo: str) -> Empleado:
        e = Empleado("Ana Ruiz", correo, "3000000000", f"D{id_rol}", self.catalogo.buscar_rol(id_rol))
        self.usuarios.insertar(e)
        return e

    def cliente(self, correo="laura@correo.co", numero="4242424242424242", sitio="tienda") -> Cliente:
        franquicia = self.catalogo.buscar_franquicia("VISA")
        c = Cliente(
            "Laura Gómez",
            correo,
            "3001234567",
            Direccion("Calle 10 # 5-20", "Bogotá", "110111"),
            Direccion("Carrera 7 # 40-10", "Bogotá", "110231"),
            TarjetaCredito(numero, date(2099, 12, 1), franquicia),
        )
        self.usuarios.insertar(c)
        s = Suscripcion(
            c,
            SitioWeb(f"{sitio}.chibchaweb.co", Plataforma.UNIX),
            self.catalogo.buscar_paquete(2),
            self.catalogo.buscar_plan(3),
            HOY,
        )
        c.agregar_suscripcion(s)
        self.suscripciones.insertar(s)
        return c

    def distribuidor(self, correo="dis@correo.co", proxima=HOY) -> Distribuidor:
        d = Distribuidor("Dora Dist", correo, "3000000001", "DOC9", "DIS-ABC123", fecha_proxima_liquidacion=proxima)
        self.usuarios.insertar(d)
        return d

    @staticmethod
    def registro(**cambios) -> DatosRegistro:
        perfil = DatosPerfil(
            "Laura Gómez", "laura@correo.co", "3001234567", "Calle 10 # 5-20", "Bogotá", "110111", "tiendalaura", "UNIX"
        )
        pago = DatosPago("Carrera 7 # 40-10", "Bogotá", "110231", "4242424242424242", date(2099, 12, 1), "123", "VISA")
        base = {
            "cuenta": DatosCuenta("dev|laura@correo.co", "Laura Gómez", "laura@correo.co"),
            "perfil": perfil,
            "id_paquete": 2,
            "id_plan": 3,
            "pago": pago,
        }
        return DatosRegistro(**{**base, **cambios})

    @staticmethod
    def pago_exitoso(suscripcion: Suscripcion, dia=date(2026, 11, 15)) -> Pago:
        pago = Pago(
            Decimal("54.00"),
            EstadoPago.EXITOSO,
            suscripcion,
            fecha=datetime(dia.year, dia.month, dia.day, 10, tzinfo=BOGOTA),
            referencia_franquicia="REF-1",
        )
        suscripcion.agregar_pago(pago)
        return pago


@pytest.fixture
def mundo(tmp_path):
    return Mundo(tmp_path)
