"""Cuentas y perfiles (DC-MDO-01): usuarios, cuenta de acceso y roles."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from chibchaweb.dominio._comun import (
    PATRON_TELEFONO,
    ahora,
    es_correo,
    misma_entidad,
    propiedad_id,
    sumar_meses,
    texto_obligatorio,
)
from chibchaweb.dominio.errores import ReglaNegocioError, ValidacionError
from chibchaweb.dominio.facturacion import CategoriaBasica, CategoriaDistribuidor, CategoriaPremium, Comision

if TYPE_CHECKING:
    from chibchaweb.dominio.cuentas.medios_pago import Direccion, MedioPago
    from chibchaweb.dominio.hospedaje import Suscripcion
    from chibchaweb.dominio.integraciones import IdentidadExterna, ValidadorMedioPago

_PATRON_DOCUMENTO = re.compile(r"^[A-Za-z0-9-]{1,20}$")
_PATRON_CODIGO_DISTRIBUIDOR = re.compile(r"^DIS-[A-Z0-9]{6}$")  # RN-15
_PROVEEDOR_PREDETERMINADO = "Google"  # D-05


def _validar_correo(correo: str | None) -> str:
    valor = (correo or "").strip().lower()
    if not es_correo(valor):
        raise ValidacionError("correo", "El correo no es válido")
    return valor


def _validar_telefono(telefono: str | None) -> str:
    valor = (telefono or "").strip()
    if not PATRON_TELEFONO.match(valor):
        raise ValidacionError("telefono", "El teléfono solo admite dígitos y espacios (máx. 20)")
    return valor


def _validar_documento(documento: str | None) -> str:
    valor = (documento or "").strip()
    if not _PATRON_DOCUMENTO.match(valor):
        raise ValidacionError("documento", "El documento debe ser alfanumérico (máx. 20)")
    return valor


def _proveedor_de(identificador_externo: str) -> str:
    """Proveedor de la identidad (P-13): prefijo ``proveedor|sub`` si lo trae; si no, el predeterminado."""
    prefijo, separador, _ = identificador_externo.partition("|")
    return prefijo if separador and prefijo else _PROVEEDOR_PREDETERMINADO


# --------------------------------------------------------------------------------------------------
# Usuarios
# --------------------------------------------------------------------------------------------------


class Usuario(ABC):
    """Datos comunes de toda persona registrada (clientes, empleados y distribuidores)."""

    id = propiedad_id()

    def __init__(
        self,
        nombre: str,
        correo: str,
        telefono: str,
        id: int | None = None,
        activo: bool = True,
        fecha_registro: datetime | None = None,
        fecha_modificacion: datetime | None = None,
        cuenta: CuentaAcceso | None = None,
    ):
        self._id = id
        self._nombre = texto_obligatorio(nombre, "nombre", 120)
        self._correo = _validar_correo(correo)
        self._telefono = _validar_telefono(telefono)
        self._activo = bool(activo)
        self._fecha_registro = fecha_registro or ahora()
        if self._fecha_registro > ahora():
            raise ValidacionError("fechaRegistro", "La fecha de registro no puede ser futura")
        self._fecha_modificacion = fecha_modificacion or self._fecha_registro
        if self._fecha_modificacion < self._fecha_registro:
            raise ValidacionError("fechaModificacion", "La fecha de modificación es anterior al registro")
        if cuenta is not None and cuenta.titular is not self:
            raise ValidacionError("cuenta", "La cuenta de acceso pertenece a otro usuario")
        self._cuenta = cuenta

    # --- getters / setters --------------------------------------------------------------------
    @property
    def nombre(self) -> str:
        return self._nombre

    @nombre.setter
    def nombre(self, valor: str) -> None:
        self._nombre = texto_obligatorio(valor, "nombre", 120)
        self._tocar()

    @property
    def correo(self) -> str:
        return self._correo

    @correo.setter
    def correo(self, valor: str) -> None:
        self._correo = _validar_correo(valor)
        self._tocar()

    @property
    def telefono(self) -> str:
        return self._telefono

    @telefono.setter
    def telefono(self, valor: str) -> None:
        self._telefono = _validar_telefono(valor)
        self._tocar()

    @property
    def activo(self) -> bool:
        return self._activo

    @property
    def fecha_registro(self) -> datetime:
        return self._fecha_registro

    @property
    def fecha_modificacion(self) -> datetime:
        return self._fecha_modificacion

    @property
    def cuenta(self) -> CuentaAcceso | None:
        return self._cuenta

    # --- métodos del modelo -------------------------------------------------------------------
    @abstractmethod
    def es_autenticable(self) -> bool:
        """Indica si el tipo de usuario puede ingresar al sistema."""

    def vincular_cuenta(self, identidad: IdentidadExterna) -> bool:
        """Crea la CuentaAcceso con el identificador verificado; ``False`` si no es autenticable o ya tiene cuenta
        (RN-03)."""
        if not self.es_autenticable() or self._cuenta is not None:
            return False
        self._cuenta = CuentaAcceso(
            identificador_externo=identidad.identificador_externo,
            proveedor=_proveedor_de(identidad.identificador_externo),
            titular=self,
        )
        self._tocar()
        return True

    def inactivar(self) -> bool:
        """Baja lógica (activo = false); ``False`` si ya estaba inactivo (RN-15, C-01)."""
        if not self._activo:
            return False
        self._activo = False
        self._tocar()
        return True

    # --- auxiliares ---------------------------------------------------------------------------
    def _tocar(self) -> None:
        self._fecha_modificacion = max(ahora(), self._fecha_registro)

    def __repr__(self) -> str:
        return f"{type(self).__name__}(id={self._id!r}, activo={self._activo})"


class Cliente(Usuario):
    """Usuario que contrata el hospedaje."""

    def __init__(
        self,
        nombre: str,
        correo: str,
        telefono: str,
        residencia: Direccion,
        facturacion: Direccion,
        medio_pago: MedioPago,
        id: int | None = None,
        activo: bool = True,
        fecha_registro: datetime | None = None,
        fecha_modificacion: datetime | None = None,
        cuenta: CuentaAcceso | None = None,
        distribuidor: Distribuidor | None = None,
        suscripciones: list[Suscripcion] | None = None,
    ):
        super().__init__(nombre, correo, telefono, id, activo, fecha_registro, fecha_modificacion, cuenta)
        self._validar_direcciones(residencia, facturacion)
        if medio_pago is None:
            raise ValidacionError("medioPago", "El medio de pago es obligatorio")
        self._residencia = residencia
        self._facturacion = facturacion
        self._medio_pago = medio_pago
        self._distribuidor = distribuidor
        self._suscripciones: list[Suscripcion] = list(suscripciones or [])

    @staticmethod
    def _validar_direcciones(residencia: Direccion | None, facturacion: Direccion | None) -> None:
        if residencia is None:
            raise ValidacionError("residencia", "La dirección de residencia es obligatoria")
        if facturacion is None:
            raise ValidacionError("facturacion", "La dirección de facturación es obligatoria")
        if residencia is facturacion:
            raise ValidacionError("facturacion", "La dirección de facturación debe ser distinta de la de residencia")

    # RN-05: el cliente no puede cambiar el correo verificado.
    @Usuario.correo.setter
    def correo(self, valor: str) -> None:
        if _validar_correo(valor) != self._correo:
            raise ReglaNegocioError("El cliente no puede cambiar su correo verificado")

    @property
    def residencia(self) -> Direccion:
        return self._residencia

    @residencia.setter
    def residencia(self, valor: Direccion) -> None:
        self._validar_direcciones(valor, self._facturacion)
        self._residencia = valor
        self._tocar()

    @property
    def facturacion(self) -> Direccion:
        return self._facturacion

    @facturacion.setter
    def facturacion(self, valor: Direccion) -> None:
        self._validar_direcciones(self._residencia, valor)
        self._facturacion = valor
        self._tocar()

    @property
    def medio_pago(self) -> MedioPago:
        return self._medio_pago

    @medio_pago.setter
    def medio_pago(self, valor: MedioPago) -> None:
        if valor is None:
            raise ValidacionError("medioPago", "El medio de pago es obligatorio")
        self._medio_pago = valor
        self._tocar()

    @property
    def distribuidor(self) -> Distribuidor | None:
        return self._distribuidor

    @property
    def suscripciones(self) -> tuple[Suscripcion, ...]:
        return tuple(self._suscripciones)

    def es_autenticable(self) -> bool:
        return True

    def asociar_distribuidor(self, distribuidor: Distribuidor) -> bool:
        """Vincula al cliente con el distribuidor que lo refirió; ``False`` si ya tiene uno o el distribuidor está
        inactivo (RN-11)."""
        if self._distribuidor is not None or not distribuidor.activo:
            return False
        self._distribuidor = distribuidor
        return True

    def validar_datos_facturacion(self, validador: ValidadorMedioPago) -> bool:
        """Valida las dos direcciones y delega en el medio de pago su validación (RF01, RN-08)."""
        if not self._residencia.validar() or not self._facturacion.validar():
            return False
        return self._medio_pago.validar(validador)

    def agregar_suscripcion(self, suscripcion: Suscripcion) -> None:
        if suscripcion.titular is not self and not misma_entidad(suscripcion.titular, self):
            raise ReglaNegocioError("La suscripción pertenece a otro cliente")
        if any(misma_entidad(s, suscripcion) for s in self._suscripciones):
            return
        self._suscripciones.append(suscripcion)

    def cancelar_suscripcion(self, suscripcion: Suscripcion) -> bool:
        """Cancela una suscripción propia; ``False`` si no le pertenece (RN-15)."""
        for actual in self._suscripciones:
            if misma_entidad(actual, suscripcion):
                actual.cancelar()  # ya cancelada: la baja del cliente sigue siendo válida
                return True
        return False


class Empleado(Usuario):
    """Usuario del personal interno; sus permisos dependen del rol."""

    def __init__(
        self,
        nombre: str,
        correo: str,
        telefono: str,
        documento: str,
        rol: Rol,
        id: int | None = None,
        activo: bool = True,
        fecha_registro: datetime | None = None,
        fecha_modificacion: datetime | None = None,
        cuenta: CuentaAcceso | None = None,
    ):
        super().__init__(nombre, correo, telefono, id, activo, fecha_registro, fecha_modificacion, cuenta)
        self._documento = _validar_documento(documento)
        if rol is None:
            raise ValidacionError("rol", "El rol es obligatorio")
        self._rol = rol

    @property
    def documento(self) -> str:
        return self._documento

    @documento.setter
    def documento(self, valor: str) -> None:
        self._documento = _validar_documento(valor)
        self._tocar()

    @property
    def rol(self) -> Rol:
        return self._rol

    # El modelo no tiene operación para editar el rol y CU-EMP-03 lo edita (ver el informe de la fase A).
    @rol.setter
    def rol(self, valor: Rol) -> None:
        if valor is None:
            raise ValidacionError("rol", "El rol es obligatorio")
        self._rol = valor
        self._tocar()

    def es_autenticable(self) -> bool:
        return True

    def puede_realizar(self, operacion: str) -> bool:
        return self._rol.permite(operacion)


class Distribuidor(Usuario):
    """Usuario que refiere clientes a cambio de una comisión. No se autentica.

    Es el contexto de la estrategia de categoría (Strategy) y liquida sus propias comisiones (RN-24 a RN-27).
    """

    def __init__(
        self,
        nombre: str,
        correo: str,
        telefono: str,
        documento: str,
        codigo: str,
        id: int | None = None,
        activo: bool = True,
        fecha_registro: datetime | None = None,
        fecha_modificacion: datetime | None = None,
        referidos: list[Cliente] | None = None,
        comisiones: list[Comision] | None = None,
        intentos_liquidacion: int = 0,
        categoria: CategoriaDistribuidor | None = None,
        fecha_proxima_liquidacion: date | None = None,
    ):
        super().__init__(nombre, correo, telefono, id, activo, fecha_registro, fecha_modificacion, None)
        self._documento = _validar_documento(documento)
        codigo = (codigo or "").strip()
        if not _PATRON_CODIGO_DISTRIBUIDOR.match(codigo):
            raise ValidacionError("codigo", "El código debe tener la forma DIS- y 6 caracteres alfanuméricos")
        self._codigo = codigo
        self._referidos: list[Cliente] = list(referidos or [])
        self._comisiones: list[Comision] = list(comisiones or [])
        if not isinstance(intentos_liquidacion, int) or intentos_liquidacion < 0:
            raise ValidacionError("intentosLiquidacion", "Los intentos de liquidación deben ser un entero ≥ 0")
        self._intentos_liquidacion = intentos_liquidacion
        self._categoria = categoria if categoria is not None else CategoriaBasica()  # RN-13: empieza BASICA
        # RN-13: la primera liquidación es un mes después del alta.
        self._fecha_proxima_liquidacion = fecha_proxima_liquidacion or sumar_meses(self._fecha_registro.date(), 1)

    @property
    def documento(self) -> str:
        return self._documento

    @documento.setter
    def documento(self, valor: str) -> None:
        self._documento = _validar_documento(valor)
        self._tocar()

    @property
    def codigo(self) -> str:
        return self._codigo

    @property
    def referidos(self) -> tuple[Cliente, ...]:
        return tuple(self._referidos)

    @property
    def comisiones(self) -> tuple[Comision, ...]:
        return tuple(self._comisiones)

    @property
    def intentos_liquidacion(self) -> int:
        return self._intentos_liquidacion

    @property
    def categoria(self) -> CategoriaDistribuidor:
        return self._categoria

    @property
    def fecha_proxima_liquidacion(self) -> date:
        return self._fecha_proxima_liquidacion

    def es_autenticable(self) -> bool:
        return False

    def agregar_referido(self, cliente: Cliente) -> bool:
        """Añade un cliente a sus referidos; ``False`` si ya estaba."""
        if any(misma_entidad(c, cliente) for c in self._referidos):
            return False
        self._referidos.append(cliente)
        return True

    def cantidad_referidos(self) -> int:
        return len(self._referidos)

    def agregar_comision(self, comision: Comision) -> None:
        if not any(misma_entidad(c, comision) for c in self._comisiones):
            self._comisiones.append(comision)

    def registrar_intento_fallido(self) -> int:
        """Suma un intento de liquidación fallido y devuelve el total (RN-27)."""
        self._intentos_liquidacion += 1
        return self._intentos_liquidacion

    def reiniciar_intentos(self) -> None:
        """Pone en cero los intentos tras una liquidación exitosa (RN-27)."""
        self._intentos_liquidacion = 0

    def recalcular_categoria(self, opciones: list[CategoriaDistribuidor]) -> bool:
        """Asigna la estrategia cuyo ``aplica_a`` es verdadero para su cantidad de referidos (RN-24).

        Devuelve ``True`` si la categoría cambió.
        """
        cantidad = self.cantidad_referidos()
        for opcion in opciones:
            if opcion.aplica_a(cantidad):
                cambio = opcion.nombre() != self._categoria.nombre()
                self._categoria = opcion
                return cambio
        return False

    def porcentaje_comision(self) -> Decimal:
        """Delega en la categoría vigente (Strategy)."""
        return self._categoria.porcentaje()

    def requiere_liquidacion(self, fecha: date) -> bool:
        """Su periodo cerró en la fecha dada o quedó pendiente de un día anterior (RN-25)."""
        return self._fecha_proxima_liquidacion <= fecha

    def liquidar(self, fecha_corte: date) -> Comision | None:
        """Crea la Comision con los pagos exitosos no comisionados de sus referidos (RN-26).

        Recalcula la categoría, toma los pagos del periodo, guarda categoría y porcentaje aplicados y marca cada pago
        como comisionado. Si no hay pagos devuelve ``None``. En ambos casos la próxima liquidación queda un mes después
        (nunca en o antes de ``fecha_corte``).
        """
        self.recalcular_categoria([CategoriaBasica(), CategoriaPremium()])
        inicio = min(sumar_meses(self._fecha_proxima_liquidacion, -1), fecha_corte)
        comision = Comision(
            inicio,
            fecha_corte,
            self.cantidad_referidos(),
            self._categoria.nombre(),
            self._categoria.porcentaje(),
            self,
        )
        for cliente in self._referidos:
            for suscripcion in cliente.suscripciones:
                for pago in suscripcion.pagos:
                    if inicio <= pago.fecha.date() <= fecha_corte:
                        comision.agregar_pago_base(pago)  # False si no está disponible: se omite
        self._avanzar_liquidacion(fecha_corte)
        if not comision.pagos_base:
            return None
        self.agregar_comision(comision)
        return comision

    def _avanzar_liquidacion(self, fecha_corte: date) -> None:
        proxima = sumar_meses(self._fecha_proxima_liquidacion, 1)
        while proxima <= fecha_corte:
            proxima = sumar_meses(proxima, 1)
        self._fecha_proxima_liquidacion = proxima


# --------------------------------------------------------------------------------------------------
# Cuenta de acceso y rol
# --------------------------------------------------------------------------------------------------


class CuentaAcceso:
    """Vínculo entre un usuario y su identidad en el proveedor OAuth 2.0 (RN-08)."""

    id = propiedad_id()

    def __init__(
        self,
        identificador_externo: str,
        proveedor: str,
        titular: Usuario,
        id: int | None = None,
        fecha_vinculacion: datetime | None = None,
        ultimo_acceso: datetime | None = None,
    ):
        self._id = id
        self._identificador_externo = texto_obligatorio(identificador_externo, "identificadorExterno", 255)
        self._proveedor = texto_obligatorio(proveedor, "proveedor", 50)
        if titular is None:
            raise ValidacionError("titular", "La cuenta necesita un titular")
        self._titular = titular
        self._fecha_vinculacion = fecha_vinculacion or ahora()
        self._ultimo_acceso = ultimo_acceso

    @property
    def identificador_externo(self) -> str:
        return self._identificador_externo

    @property
    def proveedor(self) -> str:
        return self._proveedor

    @property
    def fecha_vinculacion(self) -> datetime:
        return self._fecha_vinculacion

    @property
    def ultimo_acceso(self) -> datetime | None:
        return self._ultimo_acceso

    @property
    def titular(self) -> Usuario:
        return self._titular

    def coincide_con(self, identificador_externo: str) -> bool:
        return self._identificador_externo == (identificador_externo or "").strip()

    def registrar_acceso(self) -> None:
        self._ultimo_acceso = ahora()

    def __repr__(self) -> str:
        return f"CuentaAcceso(id={self._id!r}, proveedor={self._proveedor!r})"


class Rol:
    """Cargo de un empleado con sus operaciones permitidas."""

    id = propiedad_id()

    def __init__(self, nombre: str, id: int | None = None, operaciones: list[str] | None = None):
        self._id = id
        self._nombre = texto_obligatorio(nombre, "nombre", 40)
        self._operaciones: list[str] = []
        for operacion in operaciones or []:
            self.otorgar(operacion)

    @property
    def nombre(self) -> str:
        return self._nombre

    @property
    def operaciones(self) -> tuple[str, ...]:
        return tuple(self._operaciones)

    def otorgar(self, operacion: str) -> None:
        operacion = texto_obligatorio(operacion, "operacion", 60)
        if operacion not in self._operaciones:
            self._operaciones.append(operacion)

    def revocar(self, operacion: str) -> bool:
        """Retira una operación permitida; ``False`` si no la tenía."""
        if operacion not in self._operaciones:
            return False
        self._operaciones.remove(operacion)
        return True

    def permite(self, operacion: str) -> bool:
        return operacion in self._operaciones

    def __repr__(self) -> str:
        return f"Rol(id={self._id!r}, nombre={self._nombre!r})"
