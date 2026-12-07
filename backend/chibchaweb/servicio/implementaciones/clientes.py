"""Clientes (CLI): consulta, modificación y baja del perfil."""

from __future__ import annotations

from chibchaweb.dominio.cuentas import Cliente, Direccion, TarjetaCredito
from chibchaweb.dominio.errores import ContingenciaActivaError, NoEncontradoError, ValidacionError
from chibchaweb.dominio.hospedaje import EstadoSuscripcion, Suscripcion
from chibchaweb.dominio.integraciones import ValidadorMedioPago
from chibchaweb.dominio.repositorios import RepositorioCatalogo, RepositorioSuscripcion, RepositorioUsuario
from chibchaweb.servicio.dto import (
    CambiosPerfil,
    DatosPago,
    DatosPerfil,
    ResultadoOperacion,
    ResultadoValidacion,
)
from chibchaweb.servicio.implementaciones._comun import (
    PAIS,
    buscar_franquicia,
    en_contingencia,
    errores_de_pago,
    errores_de_perfil,
    exito,
    fallo,
    nombre_de_sitio,
    plataforma_de,
    subdominio_de,
    tarjeta_de,
    validacion,
)
from chibchaweb.servicio.interfaces import ServicioClientes


class ServicioClientesImpl(ServicioClientes):
    def __init__(
        self,
        validador: ValidadorMedioPago,
        usuarios: RepositorioUsuario,
        catalogo: RepositorioCatalogo,
        suscripciones: RepositorioSuscripcion,
    ):
        self._validador = validador
        self._usuarios = usuarios
        self._catalogo = catalogo
        self._suscripciones = suscripciones

    def consultar_perfil(self, id_cliente: int) -> CambiosPerfil:
        """CU-CLI-03. Perfil actual; el número de tarjeta va enmascarado y el código de seguridad vacío."""
        cliente = self._cliente(id_cliente)
        s = self._principal(cliente)
        mascara = cliente.medio_pago.descripcion().split(" ", 1)[1]  # "•••• 4242"
        tarjeta = cliente.medio_pago if isinstance(cliente.medio_pago, TarjetaCredito) else None
        personales = DatosPerfil(
            nombre=cliente.nombre,
            correo=cliente.correo,
            telefono=cliente.telefono,
            linea_residencia=cliente.residencia.linea,
            ciudad_residencia=cliente.residencia.ciudad,
            codigo_postal_residencia=cliente.residencia.codigo_postal,
            sitio=nombre_de_sitio(s.sitio.subdominio) if s else "",
            plataforma=s.sitio.plataforma.value if s else "",
        )
        pago = DatosPago(
            linea_facturacion=cliente.facturacion.linea,
            ciudad_facturacion=cliente.facturacion.ciudad,
            codigo_postal_facturacion=cliente.facturacion.codigo_postal,
            numero_tarjeta=mascara,
            vencimiento=tarjeta.vencimiento if tarjeta else None,
            codigo_seguridad="",
            franquicia=tarjeta.franquicia.nombre if tarjeta else "",
        )
        return CambiosPerfil(personales, s.paquete.id if s else None, s.plan.id if s else None, pago)

    def validar_datos_perfil(self, datos: DatosPerfil) -> ResultadoValidacion:
        return validacion(errores_de_perfil(datos))

    def validar_datos_pago(self, datos: DatosPago) -> ResultadoValidacion:
        return validacion(errores_de_pago(datos, self._catalogo, self._validador))

    def guardar_cambios(self, id_cliente: int, cambios: CambiosPerfil) -> ResultadoOperacion:
        """CU-CLI-03 (RN-14). Una sola parte por operación: datos personales, paquete y plan, o pago."""
        partes = [
            cambios.datos_personales is not None,
            cambios.id_paquete is not None or cambios.id_plan is not None,
            cambios.datos_pago is not None,
        ]
        if sum(partes) != 1:
            return fallo("Envíe una sola parte del perfil por operación")
        cliente = self._cliente(id_cliente)
        if not cliente.activo:
            return fallo("El cliente está inactivo")
        try:
            if cambios.datos_personales is not None:
                resultado = self._guardar_personales(cliente, cambios.datos_personales)
            elif cambios.datos_pago is not None:
                resultado = self._guardar_pago(cliente, cambios.datos_pago)
            else:
                resultado = self._guardar_paquete_plan(cliente, cambios)
        except ValidacionError as error:
            return fallo(f"{error.campo}: {error.mensaje}")
        except ContingenciaActivaError:
            return en_contingencia()
        return resultado

    def verificar_correo(self, id_cliente: int, correo_ingresado: str) -> ResultadoValidacion:
        """CU-CLI-02 (RN-15)."""
        cliente = self._cliente(id_cliente)
        if (correo_ingresado or "").strip().lower() != cliente.correo:
            return validacion(["correoIngresado: El correo no coincide con el registrado"])
        return validacion([])

    def eliminar_perfil(self, id_cliente: int) -> ResultadoOperacion:
        """CU-CLI-02 (RN-15). Inactiva al cliente y cancela sus suscripciones."""
        cliente = self._cliente(id_cliente)
        if not cliente.inactivar():
            return fallo("El perfil ya estaba inactivo")
        try:
            for suscripcion in cliente.suscripciones:
                if cliente.cancelar_suscripcion(suscripcion):
                    self._suscripciones.actualizar(suscripcion)
            self._usuarios.actualizar(cliente)
        except ContingenciaActivaError:
            return en_contingencia()
        return exito("Perfil eliminado")

    # --- partes del perfil ------------------------------------------------------------------------
    def _guardar_personales(self, cliente: Cliente, datos: DatosPerfil) -> ResultadoOperacion:
        errores = errores_de_perfil(datos)
        if errores:
            return fallo(errores[0])
        cliente.telefono = datos.telefono
        actual = cliente.residencia
        cliente.residencia = Direccion(
            datos.linea_residencia, datos.ciudad_residencia, datos.codigo_postal_residencia, PAIS, actual.id
        )
        suscripcion = self._principal(cliente)
        if suscripcion is not None:
            if nombre_de_sitio(suscripcion.sitio.subdominio) != datos.sitio.strip().lower():
                suscripcion.sitio.subdominio = subdominio_de(datos.sitio)
            suscripcion.sitio.plataforma = plataforma_de(datos.plataforma)  # type: ignore[assignment]
        self._usuarios.actualizar(cliente)
        if suscripcion is not None:
            self._suscripciones.actualizar(suscripcion)
        return exito("Datos personales actualizados")

    def _guardar_pago(self, cliente: Cliente, datos: DatosPago) -> ResultadoOperacion:
        franquicia = buscar_franquicia(self._catalogo, datos.franquicia)  # una sola lectura (D-27)
        errores = errores_de_pago(datos, self._catalogo, self._validador, franquicia)
        if errores:
            return fallo(errores[0])
        cliente.facturacion = Direccion(
            datos.linea_facturacion,
            datos.ciudad_facturacion,
            datos.codigo_postal_facturacion,
            PAIS,
            cliente.facturacion.id,
        )
        cliente.medio_pago = tarjeta_de(datos, franquicia, cliente.medio_pago.id)  # type: ignore[arg-type]
        if not cliente.validar_datos_facturacion(self._validador):  # RN-08
            return fallo("Los datos de facturación no son válidos")
        self._usuarios.actualizar(cliente)
        return exito("Datos de pago actualizados")

    def _guardar_paquete_plan(self, cliente: Cliente, cambios: CambiosPerfil) -> ResultadoOperacion:
        suscripcion = self._principal(cliente)
        if suscripcion is None:
            return fallo("El cliente no tiene una suscripción")
        try:
            paquete = self._catalogo.buscar_paquete(cambios.id_paquete) if cambios.id_paquete is not None else None
            plan = self._catalogo.buscar_plan(cambios.id_plan) if cambios.id_plan is not None else None
        except NoEncontradoError:
            return fallo("idPaquete: El paquete o el plan elegido no existe")
        cambio = False
        if paquete is not None:
            cambio = suscripcion.cambiar_paquete(paquete) or cambio
        if plan is not None:
            cambio = suscripcion.cambiar_plan(plan) or cambio
        if not cambio:
            return fallo("No hubo cambios: el paquete y el plan son los actuales o la suscripción no admite cambios")
        self._suscripciones.actualizar(suscripcion)  # aplica desde el próximo corte
        return exito("Paquete y plan actualizados desde el próximo corte")

    # --- auxiliares ---------------------------------------------------------------------------
    def _cliente(self, id_cliente: int) -> Cliente:
        usuario = self._usuarios.buscar_por_id(id_cliente)
        if not isinstance(usuario, Cliente):
            raise NoEncontradoError(f"No existe el cliente {id_cliente}")
        return usuario

    @staticmethod
    def _principal(cliente: Cliente) -> Suscripcion | None:
        """La primera suscripción que admite cambios o, si no hay, la primera."""
        todas = list(cliente.suscripciones)
        vigentes = [s for s in todas if s.estado in (EstadoSuscripcion.ACTIVA, EstadoSuscripcion.EN_MORA)]
        return (vigentes or todas or [None])[0]
