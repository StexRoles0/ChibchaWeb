"""Migración (DC-MDO-01): proceso en dos fases con punto de control manual y su log."""

from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING

from chibchaweb.dominio._comun import ahora, propiedad_id, texto_obligatorio
from chibchaweb.dominio.errores import EstadoInvalidoError, ReglaNegocioError, ValidacionError
from chibchaweb.dominio.migracion.registros import (
    ClienteLegado,
    CreadorRegistroLegado,
    HostingLegado,
    PagoLegado,
    RegistroLegado,
)

if TYPE_CHECKING:
    from chibchaweb.dominio.cuentas import Empleado
    from chibchaweb.dominio.integraciones import FuenteLegada


class EstadoMigracion(enum.Enum):
    """Estados del proceso de migración (RN-32)."""

    CREADA = "CREADA"
    SIMULADA = "SIMULADA"
    APROBADA = "APROBADA"
    EJECUTADA = "EJECUTADA"
    REVERTIDA = "REVERTIDA"
    CANCELADA = "CANCELADA"


class NivelLog(enum.Enum):
    """Severidad de una entrada del log."""

    INFO = "INFO"
    ADVERTENCIA = "ADVERTENCIA"
    ERROR = "ERROR"


class EntradaLog:
    """Línea del log de una migración."""

    id = propiedad_id()

    def __init__(
        self,
        nivel: NivelLog,
        mensaje: str,
        id: int | None = None,
        fecha: datetime | None = None,
        identificador_legado: str | None = None,
        tipo_registro: str | None = None,
    ):
        if not isinstance(nivel, NivelLog):
            raise ValidacionError("nivel", "Nivel de log inválido")
        self._id = id
        self._fecha = fecha or ahora()
        self._nivel = nivel
        self._mensaje = texto_obligatorio(mensaje, "mensaje", 4000)
        self._identificador_legado = (identificador_legado or "")[:50] or None
        if tipo_registro is not None and tipo_registro not in ("CLIENTE", "HOSTING", "PAGO"):
            raise ValidacionError("tipoRegistro", "Tipo de registro legado inválido")
        self._tipo_registro = tipo_registro

    @property
    def fecha(self) -> datetime:
        return self._fecha

    @property
    def nivel(self) -> NivelLog:
        return self._nivel

    @property
    def mensaje(self) -> str:
        return self._mensaje

    @property
    def identificador_legado(self) -> str | None:
        return self._identificador_legado

    @property
    def tipo_registro(self) -> str | None:
        return self._tipo_registro

    def es_error(self) -> bool:
        return self._nivel is NivelLog.ERROR

    def __repr__(self) -> str:
        return f"EntradaLog({self._nivel.value}, {self._tipo_registro}, {self._identificador_legado!r})"


# --------------------------------------------------------------------------------------------------
# Proceso de migración
# --------------------------------------------------------------------------------------------------


class ProcesoMigracion:
    """Migración en dos fases (simulación y ejecución real) con punto de control manual."""

    id = propiedad_id()

    def __init__(
        self,
        ejecutor: Empleado,
        creador: CreadorRegistroLegado,
        id: int | None = None,
        fecha_inicio: datetime | None = None,
        fecha_fin: datetime | None = None,
        estado: EstadoMigracion = EstadoMigracion.CREADA,
        log: list[EntradaLog] | None = None,
    ):
        if ejecutor is None:
            raise ValidacionError("ejecutor", "El proceso necesita un ejecutor")
        if creador is None:
            raise ValidacionError("creador", "Se necesita el creador de registros legados")
        if not isinstance(estado, EstadoMigracion):
            raise ValidacionError("estado", "Estado de migración inválido")
        self._id = id
        self._fecha_inicio = fecha_inicio or ahora()
        self._fecha_fin = fecha_fin
        self._estado = estado
        self._ejecutor = ejecutor
        self._registros: list[RegistroLegado] = []
        self._log: list[EntradaLog] = list(log or [])
        self._creador = creador

    @property
    def fecha_inicio(self) -> datetime:
        return self._fecha_inicio

    @property
    def fecha_fin(self) -> datetime | None:
        return self._fecha_fin

    @property
    def estado(self) -> EstadoMigracion:
        return self._estado

    @property
    def ejecutor(self) -> Empleado:
        return self._ejecutor

    @property
    def registros(self) -> tuple[RegistroLegado, ...]:
        return tuple(self._registros)

    @property
    def log(self) -> tuple[EntradaLog, ...]:
        return tuple(self._log)

    @property
    def creador(self) -> CreadorRegistroLegado:
        return self._creador

    def simular(self, fuente: FuenteLegada) -> None:
        """RN-33: crea y valida cada registro, y escribe INFO o ERROR en el log sin escribir datos de negocio."""
        if self._estado is not EstadoMigracion.CREADA:
            raise EstadoInvalidoError(f"Solo se simula un proceso CREADO, no uno {self._estado.value}")
        desconocidos = self._leer(fuente)
        for registro in self._registros:
            tipo = self._tipo_de(registro)
            if registro.valido:
                entrada = EntradaLog(NivelLog.INFO, "Registro válido", None, None, registro.identificador_legado, tipo)
            else:
                mensaje = registro.describir_errores() or "Registro inválido"
                entrada = EntradaLog(NivelLog.ERROR, mensaje, None, None, registro.identificador_legado, tipo)
            self.agregar_entrada(entrada)
        for linea in desconocidos:
            self.agregar_entrada(EntradaLog(NivelLog.ERROR, f"Registro sin tipo reconocido: {linea[:200]}"))
        self._estado = EstadoMigracion.SIMULADA

    def agregar_entrada(self, entrada: EntradaLog) -> None:
        self._log.append(entrada)

    def agregar_registro(self, registro: RegistroLegado) -> None:
        """Añade un registro leído del sistema legado (no se persiste)."""
        self._registros.append(registro)

    def cantidad_validos(self) -> int:
        return sum(1 for r in self._registros if r.valido)

    def cantidad_invalidos(self) -> int:
        return sum(1 for r in self._registros if not r.valido)

    def registros_validos(self) -> tuple[RegistroLegado, ...]:
        """Los registros que pasaron la validación, en el orden en que se leyeron."""
        return tuple(r for r in self._registros if r.valido)

    def entradas(self) -> tuple[EntradaLog, ...]:
        """Las entradas del log en orden."""
        return tuple(self._log)

    def aprobar(self) -> bool:
        """Pasa a APROBADA; ``False`` si no está SIMULADA (RN-32)."""
        return self._transicion((EstadoMigracion.SIMULADA,), EstadoMigracion.APROBADA)

    def cancelar(self) -> bool:
        """Pasa a CANCELADA; ``False`` si ya se ejecutó (solo desde CREADA o SIMULADA, RN-32)."""
        return self._transicion((EstadoMigracion.CREADA, EstadoMigracion.SIMULADA), EstadoMigracion.CANCELADA, True)

    def puede_ejecutarse(self) -> bool:
        return self._estado is EstadoMigracion.APROBADA

    def marcar_ejecutado(self) -> bool:
        """Pasa a EJECUTADA y registra la fecha de fin; ``False`` si no está APROBADA."""
        return self._transicion((EstadoMigracion.APROBADA,), EstadoMigracion.EJECUTADA, True)

    def marcar_revertido(self) -> bool:
        """Pasa a REVERTIDA y registra la fecha de fin; ``False`` si no está APROBADA."""
        return self._transicion((EstadoMigracion.APROBADA,), EstadoMigracion.REVERTIDA, True)

    def preparar_ejecucion(self, fuente: FuenteLegada) -> None:
        """RN-34: vuelve a leer sin escribir en el log y exige los mismos válidos que la simulación."""
        if not self.puede_ejecutarse():
            raise EstadoInvalidoError("El proceso debe estar APROBADO para ejecutarse")
        self._leer(fuente)
        validos_simulacion = sum(1 for e in self._log if e.nivel is NivelLog.INFO and e.tipo_registro is not None)
        if self.cantidad_validos() != validos_simulacion:
            raise ReglaNegocioError("La fuente cambió desde la simulación")

    # --- auxiliares ---------------------------------------------------------------------------
    def _transicion(self, desde: tuple[EstadoMigracion, ...], hacia: EstadoMigracion, termina: bool = False) -> bool:
        if self._estado not in desde:
            return False
        self._estado = hacia
        if termina:
            self._fecha_fin = ahora()
        return True

    @staticmethod
    def _tipo_de(registro: RegistroLegado) -> str | None:
        return {ClienteLegado: "CLIENTE", HostingLegado: "HOSTING", PagoLegado: "PAGO"}.get(type(registro))

    def _leer(self, fuente: FuenteLegada) -> list[str]:
        """Crea los registros con el creador (Factory Method) y verifica las referencias entre ellos."""
        self._registros = []
        desconocidos: list[str] = []
        for linea in fuente.leer_registros():
            tipo, separador, datos = (linea or "").partition("|")
            if not separador or tipo.strip().upper() not in CreadorRegistroLegado.TIPOS:
                desconocidos.append(linea or "")
                continue
            registro = self._creador.crear_registro(tipo.strip().upper(), datos)
            registro.validar()
            self.agregar_registro(registro)
        self._verificar_referencias()
        return desconocidos

    def _verificar_referencias(self) -> None:
        """Clientes únicos; hosting y pagos de clientes válidos; subdominios únicos; pagos con hosting."""
        clientes: set[str] = set()
        correos: set[str] = set()
        for r in self._registros:
            if isinstance(r, ClienteLegado) and r.valido:
                if r.identificador_legado in clientes:
                    r._invalidar("Identificador de cliente repetido")
                elif r.correo in correos:
                    r._invalidar("Correo repetido")
                else:
                    clientes.add(r.identificador_legado)
                    correos.add(r.correo)
        con_hosting: set[str] = set()
        subdominios: set[str] = set()
        for r in self._registros:
            if isinstance(r, HostingLegado) and r.valido:
                if r.identificador_cliente not in clientes:
                    r._invalidar(f"El cliente {r.identificador_cliente} no existe entre los clientes migrados")
                elif r.subdominio in subdominios:
                    r._invalidar("Subdominio repetido")
                else:
                    subdominios.add(r.subdominio)
                    con_hosting.add(r.identificador_cliente)
        for r in self._registros:
            if isinstance(r, PagoLegado) and r.valido:
                if r.identificador_cliente not in clientes:
                    r._invalidar(f"El cliente {r.identificador_cliente} no existe entre los clientes migrados")
                elif r.identificador_cliente not in con_hosting:
                    r._invalidar("El cliente no tiene un hospedaje válido al que asociar el pago")

    def __repr__(self) -> str:
        return f"ProcesoMigracion(id={self._id!r}, estado={self._estado.value})"
