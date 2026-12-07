"""Los 21 objetos de transferencia de la capa de servicio (DC-SRV-01).

Son ``@dataclass(frozen=True)`` con los atributos del modelo en ``snake_case``; la capa web los convierte a
``camelCase``. Las colecciones ``[0..*]`` son tuplas. Los campos con rango ``[0..1]`` admiten ``None``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class DatosCuenta:
    identificador_externo: str
    nombre: str
    correo: str


@dataclass(frozen=True)
class DatosPerfil:
    nombre: str
    correo: str
    telefono: str
    linea_residencia: str
    ciudad_residencia: str
    codigo_postal_residencia: str
    sitio: str
    plataforma: str


@dataclass(frozen=True)
class DatosPago:
    linea_facturacion: str
    ciudad_facturacion: str
    codigo_postal_facturacion: str
    numero_tarjeta: str
    vencimiento: date | None
    codigo_seguridad: str
    franquicia: str

    def __repr__(self) -> str:
        """Sin número de tarjeta ni código de seguridad: nunca deben llegar a un log (RN-10)."""
        return f"DatosPago(franquicia={self.franquicia!r})"


@dataclass(frozen=True)
class DatosRegistro:
    """``id_paquete``, ``id_plan`` y ``pago`` llegan en los pasos M-03 y M-04; M-02 valida solo ``perfil`` (D-23)."""

    cuenta: DatosCuenta
    perfil: DatosPerfil | None = None
    id_paquete: int | None = None
    id_plan: int | None = None
    pago: DatosPago | None = None
    codigo_distribuidor: str | None = None


@dataclass(frozen=True)
class CambiosPerfil:
    datos_personales: DatosPerfil | None = None
    id_paquete: int | None = None
    id_plan: int | None = None
    datos_pago: DatosPago | None = None


@dataclass(frozen=True)
class DatosEmpleado:
    nombre: str
    documento: str
    correo: str
    telefono: str
    id_cargo: int


@dataclass(frozen=True)
class DatosDistribuidor:
    nombre: str
    documento: str
    correo: str
    telefono: str


@dataclass(frozen=True)
class DatosSolicitudDominio:
    id_cliente: int
    nombre: str
    extension: str


@dataclass(frozen=True)
class DatosTicket:
    id_usuario: int
    categoria: str
    descripcion: str


@dataclass(frozen=True)
class ResultadoConsultaUsuario:
    registrado: bool
    datos_autenticados: DatosCuenta
    id_usuario: int | None = None
    tipo_usuario: str | None = None
    rol: str | None = None
    operaciones: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResultadoValidacion:
    valido: bool
    errores: tuple[str, ...] = ()  # cada uno "campo: mensaje"


@dataclass(frozen=True)
class ResultadoVerificacionCodigo:
    valido: bool
    id_distribuidor: int | None = None
    nombre_distribuidor: str | None = None


@dataclass(frozen=True)
class ResultadoOperacion:
    exito: bool
    mensaje: str
    id_generado: int | None = None
    en_contingencia: bool = False


@dataclass(frozen=True)
class ResultadoConsulta:
    exito: bool
    mensaje: str | None = None
    registros: tuple[str, ...] = ()
    detalle_registro: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResultadoEnvio:
    solicitud: DatosSolicitudDominio
    exito: bool
    xml_generado: str
    causa: str | None = None


@dataclass(frozen=True)
class LiquidacionComision:
    id_comision: int
    id_distribuidor: int
    monto_comision: Decimal


@dataclass(frozen=True)
class ResultadoEmision:
    exito: bool
    numero_cheque: str | None = None
    en_contingencia: bool = False


@dataclass(frozen=True)
class ResultadoSimulacion:
    id_proceso: int
    exito: bool
    registros_leidos: int


@dataclass(frozen=True)
class LogSimulacion:
    registros_validos: int
    registros_invalidos: int
    entradas: tuple[str, ...] = field(default=())  # "NIVEL|tipo|idLegado|mensaje"


@dataclass(frozen=True)
class ResultadoMigracion:
    exito: bool
    estado: str
    registros_migrados: int
    causa: str | None = None


@dataclass(frozen=True)
class ReporteMigracion:
    id_proceso: int
    clientes_migrados: int
    suscripciones_migradas: int
    pagos_migrados: int
    fecha_fin: datetime
