"""Las 11 interfaces ``ServicioX`` del modelo (DC-SRV-01). Solo firmas; las implementaciones van aparte."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from chibchaweb.servicio.dto import (
    CambiosPerfil,
    DatosDistribuidor,
    DatosEmpleado,
    DatosPago,
    DatosPerfil,
    DatosRegistro,
    DatosSolicitudDominio,
    DatosTicket,
    LiquidacionComision,
    LogSimulacion,
    ReporteMigracion,
    ResultadoConsulta,
    ResultadoConsultaUsuario,
    ResultadoEmision,
    ResultadoEnvio,
    ResultadoMigracion,
    ResultadoOperacion,
    ResultadoSimulacion,
    ResultadoValidacion,
    ResultadoVerificacionCodigo,
)


class ServicioAcceso(ABC):
    @abstractmethod
    def iniciar_sesion(self, codigo_autorizacion: str) -> ResultadoConsultaUsuario: ...

    @abstractmethod
    def determinar_rol(self, id_usuario: int) -> str: ...

    @abstractmethod
    def validar_registro(self, registro: DatosRegistro) -> ResultadoValidacion: ...

    @abstractmethod
    def validar_datos_pago(self, registro: DatosRegistro) -> ResultadoValidacion: ...

    @abstractmethod
    def verificar_codigo_distribuidor(self, registro: DatosRegistro) -> ResultadoVerificacionCodigo: ...

    @abstractmethod
    def registrarse(self, registro: DatosRegistro) -> ResultadoOperacion: ...

    @abstractmethod
    def consultar_paquetes(self) -> ResultadoConsulta: ...

    @abstractmethod
    def consultar_planes(self) -> ResultadoConsulta: ...


class ServicioClientes(ABC):
    @abstractmethod
    def consultar_perfil(self, id_cliente: int) -> CambiosPerfil: ...

    @abstractmethod
    def validar_datos_perfil(self, datos: DatosPerfil) -> ResultadoValidacion: ...

    @abstractmethod
    def validar_datos_pago(self, datos: DatosPago) -> ResultadoValidacion: ...

    @abstractmethod
    def guardar_cambios(self, id_cliente: int, cambios: CambiosPerfil) -> ResultadoOperacion: ...

    @abstractmethod
    def verificar_correo(self, id_cliente: int, correo_ingresado: str) -> ResultadoValidacion: ...

    @abstractmethod
    def eliminar_perfil(self, id_cliente: int) -> ResultadoOperacion: ...


class ServicioEmpleados(ABC):
    @abstractmethod
    def validar_empleado(self, datos: DatosEmpleado) -> ResultadoValidacion: ...

    @abstractmethod
    def crear_empleado(self, datos: DatosEmpleado) -> ResultadoOperacion: ...

    @abstractmethod
    def modificar_empleado(self, id_empleado: int, cambios: DatosEmpleado) -> ResultadoOperacion: ...

    @abstractmethod
    def eliminar_empleado(self, id_empleado: int) -> ResultadoOperacion: ...

    @abstractmethod
    def consultar_roles(self) -> ResultadoConsulta: ...


class ServicioDistribuidores(ABC):
    @abstractmethod
    def validar_distribuidor(self, datos: DatosDistribuidor) -> ResultadoValidacion: ...

    @abstractmethod
    def crear_distribuidor(self, datos: DatosDistribuidor) -> ResultadoOperacion: ...

    @abstractmethod
    def modificar_distribuidor(self, id_distribuidor: int, cambios: DatosDistribuidor) -> ResultadoOperacion: ...

    @abstractmethod
    def eliminar_distribuidor(self, id_distribuidor: int) -> ResultadoOperacion: ...


class ServicioConsultas(ABC):
    @abstractmethod
    def consultar_listado(self, tipo_entidad: str) -> ResultadoConsulta: ...

    @abstractmethod
    def consultar_detalle(self, tipo_entidad: str, id_seleccionado: int) -> ResultadoConsulta: ...


class ServicioFacturacion(ABC):
    @abstractmethod
    def cargar_pago(self, fecha: date) -> int: ...


class ServicioDominios(ABC):
    @abstractmethod
    def validar_solicitud(self, solicitud: DatosSolicitudDominio) -> ResultadoValidacion: ...

    @abstractmethod
    def generar_y_enviar_solicitud_xml(self, datos_solicitud: DatosSolicitudDominio) -> ResultadoEnvio: ...

    @abstractmethod
    def registrar_solicitud_dominio(self, solicitud: DatosSolicitudDominio) -> ResultadoOperacion: ...


class ServicioComisiones(ABC):
    @abstractmethod
    def calcular_comision(self, fecha: date) -> int: ...

    @abstractmethod
    def generar_cheque(self, liquidacion: LiquidacionComision) -> ResultadoEmision: ...


class ServicioSoporte(ABC):
    @abstractmethod
    def validar_ticket(self, datos_ticket: DatosTicket) -> ResultadoValidacion: ...

    @abstractmethod
    def registrar_ticket(self, datos_ticket: DatosTicket) -> ResultadoOperacion: ...

    @abstractmethod
    def consultar_tickets_diario(self, fecha: date) -> ResultadoConsulta: ...

    @abstractmethod
    def marcar_resuelto(self, id_ticket: int, id_empleado: int, observacion: str) -> ResultadoOperacion: ...

    @abstractmethod
    def escalar_ticket(self, id_ticket: int, id_empleado: int, observacion: str) -> ResultadoOperacion: ...


class ServicioMigracion(ABC):
    @abstractmethod
    def simular_migracion(self, id_ejecutor: int) -> ResultadoSimulacion: ...

    @abstractmethod
    def generar_log_simulacion(self, id_proceso: int) -> LogSimulacion: ...

    @abstractmethod
    def ejecutar_migracion(self, id_proceso: int) -> ResultadoMigracion: ...

    @abstractmethod
    def generar_reporte_final(self, id_proceso: int) -> ReporteMigracion: ...

    @abstractmethod
    def cancelar_migracion(self, id_proceso: int) -> ResultadoOperacion: ...


class ServicioContingencia(ABC):
    @abstractmethod
    def cambiar_algoritmo_cifrado(self, nombre: str) -> ResultadoOperacion: ...

    @abstractmethod
    def sincronizar_respaldo(self) -> ResultadoOperacion: ...
