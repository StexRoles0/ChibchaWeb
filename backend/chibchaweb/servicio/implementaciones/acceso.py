"""Acceso (AUTH): inicio de sesión con el proveedor externo y autorregistro de clientes."""

from __future__ import annotations

from chibchaweb.dominio.cuentas import Cliente, Direccion, Empleado, Franquicia
from chibchaweb.dominio.errores import (
    AutorizacionFallidaError,
    ContingenciaActivaError,
    DuplicadoError,
    ErrorDominio,
    NoEncontradoError,
    UsuarioInactivoError,
    ValidacionError,
)
from chibchaweb.dominio.hospedaje import SitioWeb, Suscripcion
from chibchaweb.dominio.integraciones import IdentidadExterna, ProveedorAutenticacion, ValidadorMedioPago
from chibchaweb.dominio.repositorios import RepositorioCatalogo, RepositorioSuscripcion, RepositorioUsuario
from chibchaweb.servicio._tiempo import hoy
from chibchaweb.servicio.dto import (
    DatosCuenta,
    DatosRegistro,
    ResultadoConsulta,
    ResultadoConsultaUsuario,
    ResultadoOperacion,
    ResultadoValidacion,
    ResultadoVerificacionCodigo,
)
from chibchaweb.servicio.implementaciones._comun import (
    PAIS,
    a_fila,
    buscar_franquicia,
    en_contingencia,
    errores_de_pago,
    errores_de_perfil,
    exito,
    fallo,
    plataforma_de,
    subdominio_de,
    tarjeta_de,
    validacion,
)
from chibchaweb.servicio.interfaces import ServicioAcceso

_ROL_CLIENTE = "Cliente"


def _cuenta(identidad: IdentidadExterna) -> DatosCuenta:
    return DatosCuenta(identidad.identificador_externo, identidad.nombre, identidad.correo)


class ServicioAccesoImpl(ServicioAcceso):
    def __init__(
        self,
        proveedor: ProveedorAutenticacion,
        validador: ValidadorMedioPago,
        usuarios: RepositorioUsuario,
        catalogo: RepositorioCatalogo,
        suscripciones: RepositorioSuscripcion,
    ):
        self._proveedor = proveedor
        self._validador = validador
        self._usuarios = usuarios
        self._catalogo = catalogo
        self._suscripciones = suscripciones

    def iniciar_sesion(self, codigo_autorizacion: str) -> ResultadoConsultaUsuario:
        """CU-AUTH-02. Busca por ``sub``; si no, por correo verificado (RN-02); si no, ofrece el registro."""
        try:
            identidad = self._proveedor.autorizar(codigo_autorizacion)
        except AutorizacionFallidaError:
            raise
        except ErrorDominio as exc:
            raise AutorizacionFallidaError("No se pudo verificar la identidad con el proveedor") from exc
        usuario = self._usuarios.buscar_por_identificador_externo(identidad.identificador_externo)
        if usuario is None and identidad.correo_verificado:
            candidato = self._usuarios.buscar_por_correo(identidad.correo)
            if candidato is not None and candidato.es_autenticable():
                self._exigir_activo(candidato.activo)
                if candidato.vincular_cuenta(identidad):  # RN-02, RN-03
                    usuario = candidato
        if usuario is None:
            return ResultadoConsultaUsuario(registrado=False, datos_autenticados=_cuenta(identidad))
        self._exigir_activo(usuario.activo)  # RN-05
        usuario.cuenta.registrar_acceso()  # type: ignore[union-attr]
        self._usuarios.actualizar(usuario)
        empleado = usuario if isinstance(usuario, Empleado) else None
        return ResultadoConsultaUsuario(
            registrado=True,
            datos_autenticados=_cuenta(identidad),
            id_usuario=usuario.id,
            tipo_usuario="EMPLEADO" if empleado else "CLIENTE",
            rol=empleado.rol.nombre if empleado else None,
            operaciones=tuple(empleado.rol.operaciones) if empleado else (),
        )

    def determinar_rol(self, id_usuario: int) -> str:
        """CU-AUTH-02. Cargo del empleado o ``Cliente``; un usuario dado de baja no tiene rol (RN-05)."""
        try:
            usuario = self._usuarios.buscar_por_id(id_usuario)
        except NoEncontradoError:
            raise UsuarioInactivoError("El usuario ya no existe") from None
        self._exigir_activo(usuario.activo)
        return usuario.rol.nombre if isinstance(usuario, Empleado) else _ROL_CLIENTE

    def validar_registro(self, registro: DatosRegistro) -> ResultadoValidacion:
        """CU-AUTH-03, paso M-02: datos personales y del sitio."""
        if registro.perfil is None:
            return validacion(["perfil: Los datos personales son obligatorios"])
        errores = errores_de_perfil(registro.perfil)
        if self._usuarios.buscar_por_correo(registro.cuenta.correo) is not None:
            errores.append("correo: Ya existe una cuenta con ese correo")
        return validacion(errores)

    def validar_datos_pago(self, registro: DatosRegistro) -> ResultadoValidacion:
        """CU-AUTH-03, paso M-04: dirección de facturación y tarjeta, con el validador externo."""
        if registro.pago is None:
            return validacion(["pago: Los datos de pago son obligatorios"])
        return validacion(errores_de_pago(registro.pago, self._catalogo, self._validador))

    def verificar_codigo_distribuidor(self, registro: DatosRegistro) -> ResultadoVerificacionCodigo:
        """RN-11. Un código inexistente o inactivo no es un error: el registro sigue sin asociación."""
        codigo = (registro.codigo_distribuidor or "").strip()
        distribuidor = self._usuarios.buscar_distribuidor_por_codigo(codigo) if codigo else None
        if distribuidor is None:
            return ResultadoVerificacionCodigo(False)
        return ResultadoVerificacionCodigo(True, distribuidor.id, distribuidor.nombre)

    def registrarse(self, registro: DatosRegistro) -> ResultadoOperacion:
        """CU-AUTH-03. Crea direcciones, tarjeta, cliente, sitio y suscripción; asocia al distribuidor si el código
        es válido (RN-11); vincula la cuenta."""
        errores = self.validar_registro(registro).errores
        if registro.pago is None:
            errores = [*errores, "pago: Los datos de pago son obligatorios"]
        if errores:
            return fallo(errores[0])
        assert registro.pago is not None
        franquicia = buscar_franquicia(self._catalogo, registro.pago.franquicia)  # una sola lectura (D-27)
        errores = errores_de_pago(registro.pago, self._catalogo, self._validador, franquicia)
        if errores:
            return fallo(errores[0])
        try:
            return self._crear(registro, franquicia)
        except ValidacionError as error:
            return fallo(f"{error.campo}: {error.mensaje}")
        except DuplicadoError as error:
            return fallo(f"{error.campo}: {error.mensaje}")

    def _crear(self, registro: DatosRegistro, franquicia: Franquicia | None) -> ResultadoOperacion:
        perfil, pago, cuenta = registro.perfil, registro.pago, registro.cuenta
        assert perfil is not None and pago is not None  # ya validados
        try:
            paquete = self._catalogo.buscar_paquete(registro.id_paquete)  # type: ignore[arg-type]
            plan = self._catalogo.buscar_plan(registro.id_plan)  # type: ignore[arg-type]
        except NoEncontradoError:
            return fallo("idPaquete: El paquete o el plan elegido no existe")
        identidad = IdentidadExterna(cuenta.identificador_externo, cuenta.nombre, cuenta.correo, True)
        cliente = Cliente(
            nombre=cuenta.nombre,
            correo=identidad.correo,
            telefono=perfil.telefono,
            residencia=Direccion(
                perfil.linea_residencia, perfil.ciudad_residencia, perfil.codigo_postal_residencia, PAIS
            ),
            facturacion=Direccion(
                pago.linea_facturacion, pago.ciudad_facturacion, pago.codigo_postal_facturacion, PAIS
            ),
            medio_pago=tarjeta_de(pago, franquicia),  # type: ignore[arg-type]
        )
        if not cliente.validar_datos_facturacion(self._validador):  # RN-08
            return fallo("Los datos de facturación no son válidos")
        sitio = SitioWeb(subdominio_de(perfil.sitio), plataforma_de(perfil.plataforma))  # type: ignore[arg-type]
        codigo = (registro.codigo_distribuidor or "").strip()
        distribuidor = self._usuarios.buscar_distribuidor_por_codigo(codigo) if codigo else None  # sin código no se lee
        if distribuidor is not None and cliente.asociar_distribuidor(distribuidor):  # RN-11
            distribuidor.agregar_referido(cliente)
        suscripcion = Suscripcion(cliente, sitio, paquete, plan, hoy())  # RN-19
        cliente.agregar_suscripcion(suscripcion)
        cliente.vincular_cuenta(identidad)
        try:
            id_cliente = self._usuarios.insertar(cliente)
            self._suscripciones.insertar(suscripcion)
        except ContingenciaActivaError:
            return en_contingencia()
        return exito("Cuenta creada", id_cliente)

    def consultar_paquetes(self) -> ResultadoConsulta:
        return self._leer(
            lambda: [
                a_fila(p.id, p.nombre, f"{p.tarifa_mensual:.2f}", p.descripcion)
                for p in self._catalogo.listar_paquetes()
            ]
        )

    def consultar_planes(self) -> ResultadoConsulta:
        return self._leer(
            lambda: [a_fila(p.id, p.nombre, p.meses, f"{p.descuento:.2f}") for p in self._catalogo.listar_planes()]
        )

    @staticmethod
    def _leer(obtener) -> ResultadoConsulta:
        try:
            return ResultadoConsulta(True, None, tuple(obtener()))
        except ContingenciaActivaError:
            return ResultadoConsulta(False, "El catálogo no pudo obtenerse; intente de nuevo más tarde")

    @staticmethod
    def _exigir_activo(activo: bool) -> None:
        if not activo:
            raise UsuarioInactivoError("El usuario está inactivo")
