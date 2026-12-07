"""Migración (MIG): datos legados en dos fases con punto de control manual."""

from __future__ import annotations

import logging

from chibchaweb.dominio.cuentas import Empleado
from chibchaweb.dominio.errores import ContingenciaActivaError, ErrorDominio, NoEncontradoError
from chibchaweb.dominio.integraciones import FuenteLegada
from chibchaweb.dominio.migracion import (
    ClienteLegado,
    CreadorRegistroLegado,
    EntradaLog,
    EstadoMigracion,
    HostingLegado,
    NivelLog,
    PagoLegado,
    ProcesoMigracion,
)
from chibchaweb.dominio.repositorios import (
    RepositorioCatalogo,
    RepositorioMigracion,
    RepositorioSuscripcion,
    RepositorioUsuario,
    UnidadDeTrabajo,
)
from chibchaweb.servicio.dto import (
    LogSimulacion,
    ReporteMigracion,
    ResultadoMigracion,
    ResultadoOperacion,
    ResultadoSimulacion,
)
from chibchaweb.servicio.implementaciones._comun import exito, fallo
from chibchaweb.servicio.interfaces import ServicioMigracion

_registro = logging.getLogger(__name__)


class ServicioMigracionImpl(ServicioMigracion):
    def __init__(
        self,
        fuente: FuenteLegada,
        creador: CreadorRegistroLegado,
        migraciones: RepositorioMigracion,
        usuarios: RepositorioUsuario,
        suscripciones: RepositorioSuscripcion,
        catalogo: RepositorioCatalogo,
        unidad_de_trabajo: UnidadDeTrabajo,
    ):
        self._fuente = fuente
        self._creador = creador
        self._migraciones = migraciones
        self._usuarios = usuarios
        self._suscripciones = suscripciones
        self._catalogo = catalogo
        self._unidad = unidad_de_trabajo

    def simular_migracion(self, id_ejecutor: int) -> ResultadoSimulacion:
        """CU-MIG-01, fase 1 (RN-33). Lee, transforma y valida sin escribir datos de negocio."""
        ejecutor = self._usuarios.buscar_por_id(id_ejecutor)
        if not isinstance(ejecutor, Empleado):
            raise NoEncontradoError(f"No existe el empleado {id_ejecutor}")
        proceso = ProcesoMigracion(ejecutor, self._creador)
        try:
            proceso.simular(self._fuente)
        except ContingenciaActivaError:
            raise
        except Exception:  # el sistema legado no se pudo leer
            _registro.exception("No se pudo leer el sistema legado")
            return ResultadoSimulacion(0, False, 0)
        id_proceso = self._migraciones.insertar(proceso)
        return ResultadoSimulacion(id_proceso, True, proceso.cantidad_validos() + proceso.cantidad_invalidos())

    def generar_log_simulacion(self, id_proceso: int) -> LogSimulacion:
        proceso = self._migraciones.buscar_por_id(id_proceso)
        entradas = proceso.entradas()
        validos = sum(1 for e in entradas if e.nivel is NivelLog.INFO and e.tipo_registro is not None)
        invalidos = sum(1 for e in entradas if e.es_error() and e.tipo_registro is not None)
        return LogSimulacion(validos, invalidos, tuple(self._linea(e) for e in entradas))

    def ejecutar_migracion(self, id_proceso: int) -> ResultadoMigracion:
        """CU-MIG-01, fase 2 (RN-34). Todo o nada: si algo falla se revierte y el proceso queda ``REVERTIDA``."""
        proceso = self._migraciones.buscar_por_id(id_proceso)
        estado = proceso.estado
        if not proceso.aprobar():
            return ResultadoMigracion(False, estado.value, 0, f"El proceso está {estado.value} y no se puede ejecutar")
        try:
            proceso.preparar_ejecucion(self._fuente)
        except ErrorDominio as error:
            return ResultadoMigracion(False, estado.value, 0, error.mensaje)
        self._unidad.iniciar()
        try:
            migrados = self._escribir(proceso)
            proceso.agregar_entrada(EntradaLog(NivelLog.INFO, f"Migración ejecutada: {migrados} registros"))
            proceso.marcar_ejecutado()
            self._migraciones.actualizar(proceso)
        except ContingenciaActivaError:
            self._revertir()
            raise
        except Exception as exc:
            self._revertir()
            return self._registrar_reversion(id_proceso, exc)
        self._unidad.confirmar()
        return ResultadoMigracion(True, proceso.estado.value, migrados)

    def generar_reporte_final(self, id_proceso: int) -> ReporteMigracion:
        """Un proceso que no se ejecutó no tiene reporte (``NoEncontradoError``)."""
        proceso = self._migraciones.buscar_por_id(id_proceso)
        if proceso.estado is not EstadoMigracion.EJECUTADA or proceso.fecha_fin is None:
            raise NoEncontradoError(f"El proceso {id_proceso} no tiene reporte: no fue ejecutado")
        migrados = {"CLIENTE": 0, "HOSTING": 0, "PAGO": 0}
        for e in proceso.entradas():  # la ejecución escribe los registros que la simulación marcó válidos
            if e.nivel is NivelLog.INFO and e.tipo_registro in migrados:
                migrados[e.tipo_registro] += 1
        return ReporteMigracion(
            id_proceso, migrados["CLIENTE"], migrados["HOSTING"], migrados["PAGO"], proceso.fecha_fin
        )

    def cancelar_migracion(self, id_proceso: int) -> ResultadoOperacion:
        proceso = self._migraciones.buscar_por_id(id_proceso)
        if not proceso.cancelar():
            return fallo(f"Un proceso {proceso.estado.value} no se puede cancelar")
        try:
            self._migraciones.actualizar(proceso)
        except ContingenciaActivaError:
            raise
        return exito("Migración cancelada; el log se conserva", id_proceso)

    # --- auxiliares -------------------------------------------------------------------------------
    def _escribir(self, proceso: ProcesoMigracion) -> int:
        """Clientes, luego suscripciones y por último pagos (RN-34). Devuelve cuántos registros escribió."""
        validos = proceso.registros_validos()
        paquetes = {p.nombre: p for p in self._catalogo.listar_paquetes()}
        planes = {p.nombre: p for p in self._catalogo.listar_planes()}
        clientes = {}
        suscripciones = {}
        escritos = 0
        for r in validos:
            if isinstance(r, ClienteLegado):
                cliente = r.a_cliente()  # RN-35: sin cuenta de acceso
                self._usuarios.insertar(cliente)
                clientes[r.identificador_legado] = cliente
                escritos += 1
        pendientes = []
        for r in validos:
            if isinstance(r, HostingLegado):
                s = r.a_suscripcion(clientes[r.identificador_cliente], paquetes[r.paquete], planes[r.plan])
                suscripciones.setdefault(r.identificador_cliente, s)
                pendientes.append(s)
                escritos += 1
        for r in validos:
            if isinstance(r, PagoLegado):
                r.a_pago(suscripciones[r.identificador_cliente])
                escritos += 1
        for s in pendientes:
            self._suscripciones.insertar(s)  # lleva sus pagos
        return escritos

    def _revertir(self) -> None:
        try:
            self._unidad.revertir()
        except Exception:  # la conexión puede estar rota: no debe tapar el error original
            _registro.exception("No se pudo revertir la unidad de trabajo de la migración")

    def _registrar_reversion(self, id_proceso: int, causa: Exception) -> ResultadoMigracion:
        """Guarda ``REVERTIDA`` ya fuera de la unidad de trabajo, tras revertir."""
        motivo = causa.mensaje if isinstance(causa, ErrorDominio) else type(causa).__name__
        proceso = self._migraciones.buscar_por_id(id_proceso)  # en la BD sigue SIMULADA
        proceso.aprobar()
        proceso.agregar_entrada(EntradaLog(NivelLog.ERROR, f"Migración revertida: {motivo}"))
        proceso.marcar_revertido()
        self._migraciones.actualizar(proceso)
        return ResultadoMigracion(False, proceso.estado.value, 0, motivo)

    @staticmethod
    def _linea(entrada: EntradaLog) -> str:
        """``NIVEL|tipo|idLegado|mensaje``; el mensaje va al final y sin saltos de línea."""
        mensaje = " ".join(entrada.mensaje.split())
        return f"{entrada.nivel.value}|{entrada.tipo_registro or ''}|{entrada.identificador_legado or ''}|{mensaje}"
