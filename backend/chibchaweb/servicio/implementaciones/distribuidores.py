"""Distribuidores (DIS): alta con código generado, modificación y baja lógica."""

from __future__ import annotations

import secrets
import string

from chibchaweb.dominio.cuentas import Distribuidor
from chibchaweb.dominio.errores import ContingenciaActivaError, DuplicadoError, NoEncontradoError, ValidacionError
from chibchaweb.dominio.repositorios import RepositorioUsuario
from chibchaweb.servicio.dto import DatosDistribuidor, ResultadoOperacion, ResultadoValidacion
from chibchaweb.servicio.implementaciones._comun import (
    en_contingencia,
    errores_de_usuario,
    exito,
    fallo,
    validacion,
)
from chibchaweb.servicio.interfaces import ServicioDistribuidores

_ALFABETO = string.ascii_uppercase + string.digits
_INTENTOS_CODIGO = 20


def _generar_codigo() -> str:
    """RN-13: ``DIS-`` + 6 caracteres alfanuméricos en mayúscula."""
    return "DIS-" + "".join(secrets.choice(_ALFABETO) for _ in range(6))


class ServicioDistribuidoresImpl(ServicioDistribuidores):
    def __init__(self, usuarios: RepositorioUsuario):
        self._usuarios = usuarios

    def validar_distribuidor(self, datos: DatosDistribuidor) -> ResultadoValidacion:
        return validacion(
            errores_de_usuario(
                nombre=datos.nombre, documento=datos.documento, correo=datos.correo, telefono=datos.telefono
            )
        )

    def crear_distribuidor(self, datos: DatosDistribuidor) -> ResultadoOperacion:
        errores = self.validar_distribuidor(datos).errores
        if errores:
            return fallo(errores[0])
        duplicado = self._duplicado(datos, None)
        if duplicado:
            return fallo(duplicado)
        for _ in range(_INTENTOS_CODIGO):
            distribuidor = Distribuidor(datos.nombre, datos.correo, datos.telefono, datos.documento, _generar_codigo())
            try:
                return exito("Distribuidor creado", self._usuarios.insertar(distribuidor))
            except ContingenciaActivaError:
                return en_contingencia()
            except DuplicadoError as error:
                if error.campo != "codigo":
                    return fallo(f"{error.campo}: {error.mensaje}")  # otro código al azar y se reintenta
        return fallo("No se pudo generar un código de distribuidor único")

    def modificar_distribuidor(self, id_distribuidor: int, cambios: DatosDistribuidor) -> ResultadoOperacion:
        distribuidor = self._buscar(id_distribuidor)
        if not distribuidor.activo:
            return fallo("Un distribuidor inactivo no se puede modificar")
        errores = self.validar_distribuidor(cambios).errores
        if errores:
            return fallo(errores[0])
        duplicado = self._duplicado(cambios, distribuidor)
        if duplicado:
            return fallo(duplicado)
        try:
            distribuidor.nombre = cambios.nombre
            distribuidor.correo = cambios.correo
            distribuidor.telefono = cambios.telefono
            distribuidor.documento = cambios.documento
            self._usuarios.actualizar(distribuidor)
        except ContingenciaActivaError:
            return en_contingencia()
        except (DuplicadoError, ValidacionError) as error:
            return fallo(f"{error.campo}: {error.mensaje}")
        return exito("Distribuidor actualizado", distribuidor.id)

    def eliminar_distribuidor(self, id_distribuidor: int) -> ResultadoOperacion:
        distribuidor = self._buscar(id_distribuidor)
        if not distribuidor.inactivar():
            return fallo("El distribuidor ya estaba inactivo")
        try:
            self._usuarios.actualizar(distribuidor)
        except ContingenciaActivaError:
            return en_contingencia()
        return exito("Distribuidor dado de baja")

    # --- auxiliares ---------------------------------------------------------------------------
    def _buscar(self, id_distribuidor: int) -> Distribuidor:
        usuario = self._usuarios.buscar_por_id(id_distribuidor)
        if not isinstance(usuario, Distribuidor):
            raise NoEncontradoError(f"No existe el distribuidor {id_distribuidor}")
        return usuario

    def _duplicado(self, datos: DatosDistribuidor, actual: Distribuidor | None) -> str | None:
        id_actual = actual.id if actual else None
        otro = self._usuarios.buscar_por_correo(datos.correo)
        if otro is not None and otro.id != id_actual:
            return "correo: Ya existe un usuario con ese correo"
        documento = datos.documento.strip()
        if any(d.documento == documento and d.id != id_actual for d in self._usuarios.buscar_distribuidores(documento)):
            return "documento: Ya existe un distribuidor con ese documento"
        return None
