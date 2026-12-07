"""Empleados (EMP): alta, modificación y baja lógica."""

from __future__ import annotations

from chibchaweb.dominio.cuentas import Empleado, Rol
from chibchaweb.dominio.errores import ContingenciaActivaError, DuplicadoError, NoEncontradoError, ValidacionError
from chibchaweb.dominio.repositorios import RepositorioCatalogo, RepositorioUsuario
from chibchaweb.servicio.dto import DatosEmpleado, ResultadoConsulta, ResultadoOperacion, ResultadoValidacion
from chibchaweb.servicio.implementaciones._comun import (
    a_fila,
    en_contingencia,
    errores_de_usuario,
    exito,
    fallo,
    validacion,
)
from chibchaweb.servicio.interfaces import ServicioEmpleados


class ServicioEmpleadosImpl(ServicioEmpleados):
    def __init__(self, usuarios: RepositorioUsuario, catalogo: RepositorioCatalogo):
        self._usuarios = usuarios
        self._catalogo = catalogo

    def validar_empleado(self, datos: DatosEmpleado) -> ResultadoValidacion:
        return validacion(self._errores(datos, self._rol(datos.id_cargo)))

    @staticmethod
    def _errores(datos: DatosEmpleado, rol: Rol | None) -> list[str]:
        errores = errores_de_usuario(
            nombre=datos.nombre, documento=datos.documento, correo=datos.correo, telefono=datos.telefono
        )
        if rol is None:
            errores.append("idCargo: El cargo no existe")
        return errores

    def crear_empleado(self, datos: DatosEmpleado) -> ResultadoOperacion:
        rol = self._rol(datos.id_cargo)  # una sola lectura del cargo (D-27)
        errores = self._errores(datos, rol)
        if errores:
            return fallo(errores[0])
        duplicado = self._duplicado(datos, None)
        if duplicado:
            return fallo(duplicado)
        empleado = Empleado(datos.nombre, datos.correo, datos.telefono, datos.documento, rol)  # type: ignore[arg-type]
        try:
            return exito("Empleado creado", self._usuarios.insertar(empleado))
        except ContingenciaActivaError:
            return en_contingencia()
        except DuplicadoError as error:
            return fallo(f"{error.campo}: {error.mensaje}")

    def modificar_empleado(self, id_empleado: int, cambios: DatosEmpleado) -> ResultadoOperacion:
        empleado = self._buscar(id_empleado)
        if not empleado.activo:
            return fallo("Un empleado inactivo no se puede modificar")
        rol = self._rol(cambios.id_cargo)  # una sola lectura del cargo (D-27)
        errores = self._errores(cambios, rol)
        if errores:
            return fallo(errores[0])
        duplicado = self._duplicado(cambios, empleado)
        if duplicado:
            return fallo(duplicado)
        try:
            empleado.nombre = cambios.nombre
            empleado.correo = cambios.correo
            empleado.telefono = cambios.telefono
            empleado.documento = cambios.documento
            empleado.rol = rol  # type: ignore[assignment]
            self._usuarios.actualizar(empleado)
        except ContingenciaActivaError:
            return en_contingencia()
        except (DuplicadoError, ValidacionError) as error:
            return fallo(f"{error.campo}: {error.mensaje}")
        return exito("Empleado actualizado", empleado.id)

    def eliminar_empleado(self, id_empleado: int) -> ResultadoOperacion:
        empleado = self._buscar(id_empleado)
        if not empleado.inactivar():
            return fallo("El empleado ya estaba inactivo")
        try:
            self._usuarios.actualizar(empleado)
        except ContingenciaActivaError:
            return en_contingencia()
        return exito("Empleado dado de baja")

    def consultar_roles(self) -> ResultadoConsulta:
        try:
            return ResultadoConsulta(True, None, tuple(a_fila(r.id, r.nombre) for r in self._catalogo.listar_roles()))
        except ContingenciaActivaError:
            return ResultadoConsulta(False, "Los cargos no pudieron obtenerse; intente de nuevo más tarde")

    # --- auxiliares ---------------------------------------------------------------------------
    def _buscar(self, id_empleado: int) -> Empleado:
        usuario = self._usuarios.buscar_por_id(id_empleado)
        if not isinstance(usuario, Empleado):
            raise NoEncontradoError(f"No existe el empleado {id_empleado}")
        return usuario

    def _rol(self, id_cargo: int) -> Rol | None:
        try:
            return self._catalogo.buscar_rol(id_cargo)
        except NoEncontradoError:
            return None

    def _duplicado(self, datos: DatosEmpleado, actual: Empleado | None) -> str | None:
        """Correo y documento únicos; al modificar se ignora al propio empleado."""
        id_actual = actual.id if actual else None
        otro = self._usuarios.buscar_por_correo(datos.correo)
        if otro is not None and otro.id != id_actual:
            return "correo: Ya existe un usuario con ese correo"
        documento = datos.documento.strip()
        if any(e.documento == documento and e.id != id_actual for e in self._usuarios.buscar_empleados(documento)):
            return "documento: Ya existe un empleado con ese documento"
        return None
