"""Vistas de la API v1: cada una llama **una** operación de servicio (excepción: el callback OAuth). Sin lógica de
negocio ni ORM; devuelven el DTO que retorna la operación (api.md)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import NotAuthenticated
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from chibchaweb.servicio.dto import DatosCuenta, DatosRegistro, ResultadoConsultaUsuario
from chibchaweb.servicio.errores import AutorizacionFallidaError
from chibchaweb.web import serializadores as ser
from chibchaweb.web.autenticacion import AutenticacionSesion
from chibchaweb.web.permisos import (
    Autenticado,
    EsCliente,
    HayIdentidadPendiente,
    TieneOperacion,
    TieneOperacionDeConsulta,
)
from chibchaweb.web.utilidades import (
    CLAVE_PENDIENTE,
    a_json,
    abrir_sesion,
    cerrar_sesion,
    consumir_estado,
    exigir_acceso_libre,
    guardar_identidad_pendiente,
    identidad_pendiente,
    nuevo_estado,
    registrar_intento_fallido,
    sesion_usuario,
    transaccional,
    url_de_autorizacion,
)
from config.contenedor import contenedor


def respuesta(dto: Any, creado: bool = False) -> Response:
    """200 con el DTO (incluso con ``exito=false``); 201 si crea; 202 si la escritura quedó respaldada (RT04)."""
    if getattr(dto, "en_contingencia", False):
        estado = 202
    elif creado and getattr(dto, "exito", True):
        estado = 201
    else:
        estado = 200
    return Response(a_json(dto), status=estado)


def _datos(clase, request, **contexto):
    s = clase(data=request.data, context=contexto)
    s.is_valid(raise_exception=True)
    return s


class VistaBase(APIView):
    authentication_classes = [AutenticacionSesion]
    permission_classes = [AllowAny]


# --- Acceso ----------------------------------------------------------------------------------------
class VistaInicioOAuth(VistaBase):
    """CU-AUTH-01: ``GET /auth/oauth/inicio[?correo=]``."""

    def get(self, request):
        exigir_acceso_libre(request)
        modelo = ser.InicioSimuladoSerializer if settings.SIMULAR_EXTERNOS else ser.InicioOAuthSerializer
        s = modelo(data=request.query_params)
        s.is_valid(raise_exception=True)
        return Response({"url": url_de_autorizacion(nuevo_estado(request), s.validated_data.get("correo"))})


class VistaCallbackOAuth(VistaBase):
    """CU-AUTH-02: ``POST /auth/oauth/callback`` (llama ``iniciar_sesion`` y ``determinar_rol``)."""

    @transaccional
    def post(self, request):
        exigir_acceso_libre(request)
        s = ser.CallbackSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        servicio = contenedor().servicio_acceso
        try:
            consumir_estado(request, s.validated_data["estado"])
            resultado = servicio.iniciar_sesion(s.validated_data["codigo"])
        except AutorizacionFallidaError:
            registrar_intento_fallido(request)  # al tercero lanza ACCESO_BLOQUEADO
            raise
        if not resultado.registrado:
            guardar_identidad_pendiente(request, resultado.datos_autenticados)
            return Response(a_json(resultado))
        rol = servicio.determinar_rol(resultado.id_usuario)
        if resultado.tipo_usuario == "EMPLEADO":
            resultado = replace(resultado, rol=rol)
        abrir_sesion(
            request,
            resultado.id_usuario,
            resultado.tipo_usuario,
            resultado.rol,
            resultado.operaciones,
            resultado.datos_autenticados.nombre,
            resultado.datos_autenticados.correo,
        )
        return Response(a_json(resultado))


class VistaSesion(VistaBase):
    """``GET /auth/sesion``: la sesión abierta o la identidad pendiente de registro."""

    def get(self, request):
        usuario = request.user
        if usuario is not None:
            cuenta = DatosCuenta("", usuario.nombre, usuario.correo)
            dto = ResultadoConsultaUsuario(
                True, cuenta, usuario.id_usuario, usuario.tipo_usuario, usuario.rol, usuario.operaciones
            )
            return Response(a_json(dto))
        if CLAVE_PENDIENTE in request.session:
            return Response(a_json(ResultadoConsultaUsuario(False, identidad_pendiente(request))))
        raise NotAuthenticated()


class VistaLogout(VistaBase):
    """``POST /auth/logout``. También cancela el registro: acepta la sesión con identidad pendiente."""

    permission_classes = [Autenticado | HayIdentidadPendiente]

    def post(self, request):
        cerrar_sesion(request)
        return Response(status=204)


class VistaValidacionRegistro(VistaBase):
    """CU-AUTH-03: ``POST /auth/registro/validacion`` (M-02: solo ``perfil``)."""

    permission_classes = [HayIdentidadPendiente]

    def post(self, request):
        s = _datos(ser.DatosRegistroSerializer, request, exigir=("perfil",))
        return respuesta(contenedor().servicio_acceso.validar_registro(s.crear_dto(identidad_pendiente(request))))


class VistaValidacionPagoRegistro(VistaBase):
    """CU-AUTH-03: ``POST /auth/registro/validacion-pago``."""

    permission_classes = [HayIdentidadPendiente]

    def post(self, request):
        s = _datos(ser.DatosRegistroSerializer, request, exigir=("pago",))
        return respuesta(contenedor().servicio_acceso.validar_datos_pago(s.crear_dto(identidad_pendiente(request))))


class VistaCodigoDistribuidor(VistaBase):
    """CU-AUTH-03: ``POST /auth/registro/codigo-distribuidor``."""

    permission_classes = [HayIdentidadPendiente]

    def post(self, request):
        s = _datos(ser.CodigoDistribuidorSerializer, request)
        datos = DatosRegistro(identidad_pendiente(request), codigo_distribuidor=s.validated_data["codigo_distribuidor"])
        return respuesta(contenedor().servicio_acceso.verificar_codigo_distribuidor(datos))


class VistaRegistro(VistaBase):
    """CU-AUTH-03: ``POST /auth/registro``. Con éxito abre la sesión del cliente nuevo."""

    permission_classes = [HayIdentidadPendiente]

    @transaccional
    def post(self, request):
        s = _datos(ser.DatosRegistroSerializer, request, exigir=("perfil", "pago", "id_paquete", "id_plan"))
        cuenta = identidad_pendiente(request)
        resultado = contenedor().servicio_acceso.registrarse(s.crear_dto(cuenta))
        if resultado.exito and not resultado.en_contingencia:
            abrir_sesion(request, resultado.id_generado, "CLIENTE", None, (), cuenta.nombre, cuenta.correo)
        return respuesta(resultado, creado=True)


class VistaPaquetes(VistaBase):
    """``GET /catalogo/paquetes``."""

    def get(self, request):
        return respuesta(contenedor().servicio_acceso.consultar_paquetes())


class VistaPlanes(VistaBase):
    """``GET /catalogo/planes``."""

    def get(self, request):
        return respuesta(contenedor().servicio_acceso.consultar_planes())


class VistaRoles(VistaBase):
    """``GET /catalogo/roles``."""

    permission_classes = [TieneOperacion("GESTIONAR_EMPLEADOS")]

    def get(self, request):
        return respuesta(contenedor().servicio_empleados.consultar_roles())


# --- Clientes --------------------------------------------------------------------------------------
class VistaPerfil(VistaBase):
    """CU-CLI-02/03: ``GET|PATCH|DELETE /clientes/me``."""

    permission_classes = [EsCliente]

    def get(self, request):
        return respuesta(contenedor().servicio_clientes.consultar_perfil(sesion_usuario(request).id_usuario))

    @transaccional
    def patch(self, request):
        s = _datos(ser.CambiosPerfilSerializer, request)
        return respuesta(
            contenedor().servicio_clientes.guardar_cambios(sesion_usuario(request).id_usuario, s.crear_dto())
        )

    @transaccional
    def delete(self, request):
        resultado = contenedor().servicio_clientes.eliminar_perfil(sesion_usuario(request).id_usuario)
        if resultado.exito and not resultado.en_contingencia:
            cerrar_sesion(request)
        return respuesta(resultado)


class VistaValidacionPerfil(VistaBase):
    permission_classes = [EsCliente]

    def post(self, request):
        s = _datos(ser.DatosPerfilSerializer, request)
        return respuesta(contenedor().servicio_clientes.validar_datos_perfil(s.crear_dto()))


class VistaValidacionPago(VistaBase):
    permission_classes = [EsCliente]

    def post(self, request):
        s = _datos(ser.DatosPagoSerializer, request)
        return respuesta(contenedor().servicio_clientes.validar_datos_pago(s.crear_dto()))


class VistaVerificacionCorreo(VistaBase):
    permission_classes = [EsCliente]

    def post(self, request):
        s = _datos(ser.CorreoSerializer, request)
        return respuesta(
            contenedor().servicio_clientes.verificar_correo(
                sesion_usuario(request).id_usuario, s.validated_data["correo_ingresado"]
            )
        )


# --- Empleados -------------------------------------------------------------------------------------
class VistaValidacionEmpleado(VistaBase):
    permission_classes = [TieneOperacion("GESTIONAR_EMPLEADOS")]

    def post(self, request):
        s = _datos(ser.EmpleadoSerializer, request)
        return respuesta(contenedor().servicio_empleados.validar_empleado(s.crear_dto()))


class VistaEmpleados(VistaBase):
    """CU-EMP-02: ``POST /empleados``."""

    permission_classes = [TieneOperacion("GESTIONAR_EMPLEADOS")]

    @transaccional
    def post(self, request):
        s = _datos(ser.EmpleadoSerializer, request)
        return respuesta(contenedor().servicio_empleados.crear_empleado(s.crear_dto()), creado=True)


class VistaEmpleado(VistaBase):
    """CU-EMP-03/04: ``PUT|DELETE /empleados/{id}``."""

    permission_classes = [TieneOperacion("GESTIONAR_EMPLEADOS")]

    @transaccional
    def put(self, request, id):
        s = _datos(ser.EmpleadoSerializer, request)
        return respuesta(contenedor().servicio_empleados.modificar_empleado(id, s.crear_dto()))

    @transaccional
    def delete(self, request, id):
        return respuesta(contenedor().servicio_empleados.eliminar_empleado(id))


# --- Distribuidores --------------------------------------------------------------------------------
class VistaValidacionDistribuidor(VistaBase):
    permission_classes = [TieneOperacion("GESTIONAR_DISTRIBUIDORES")]

    def post(self, request):
        s = _datos(ser.DistribuidorSerializer, request)
        return respuesta(contenedor().servicio_distribuidores.validar_distribuidor(s.crear_dto()))


class VistaDistribuidores(VistaBase):
    """CU-DIS-02: ``POST /distribuidores``."""

    permission_classes = [TieneOperacion("GESTIONAR_DISTRIBUIDORES")]

    @transaccional
    def post(self, request):
        s = _datos(ser.DistribuidorSerializer, request)
        return respuesta(contenedor().servicio_distribuidores.crear_distribuidor(s.crear_dto()), creado=True)


class VistaDistribuidor(VistaBase):
    """CU-DIS-03/04: ``PUT|DELETE /distribuidores/{id}``."""

    permission_classes = [TieneOperacion("GESTIONAR_DISTRIBUIDORES")]

    @transaccional
    def put(self, request, id):
        s = _datos(ser.DistribuidorSerializer, request)
        return respuesta(contenedor().servicio_distribuidores.modificar_distribuidor(id, s.crear_dto()))

    @transaccional
    def delete(self, request, id):
        return respuesta(contenedor().servicio_distribuidores.eliminar_distribuidor(id))


# --- Consultas -------------------------------------------------------------------------------------
class VistaConsultaListado(VistaBase):
    """CU-CON-01: ``GET /consultas/{tipoEntidad}``."""

    permission_classes = [TieneOperacionDeConsulta]

    def get(self, request, tipo):
        return respuesta(contenedor().servicio_consultas.consultar_listado(tipo))


class VistaConsultaDetalle(VistaBase):
    """CU-CON-02: ``GET /consultas/{tipoEntidad}/{id}``."""

    permission_classes = [TieneOperacionDeConsulta]

    def get(self, request, tipo, id):
        return respuesta(contenedor().servicio_consultas.consultar_detalle(tipo, id))


# --- Dominios --------------------------------------------------------------------------------------
class VistaValidacionSolicitud(VistaBase):
    permission_classes = [EsCliente]

    def post(self, request):
        s = _datos(ser.SolicitudDominioSerializer, request)
        return respuesta(
            contenedor().servicio_dominios.validar_solicitud(s.crear_dto(sesion_usuario(request).id_usuario))
        )


class VistaSolicitudes(VistaBase):
    """CU-DOM-01: ``POST /dominios/solicitudes`` (queda ``REGISTRADA``, D-19)."""

    permission_classes = [EsCliente]

    @transaccional
    def post(self, request):
        s = _datos(ser.SolicitudDominioSerializer, request)
        resultado = contenedor().servicio_dominios.registrar_solicitud_dominio(
            s.crear_dto(sesion_usuario(request).id_usuario)
        )
        return respuesta(resultado, creado=True)


class VistaEnvioSolicitud(VistaBase):
    """CU-DOM-02: ``POST /dominios/solicitudes/envio``."""

    permission_classes = [EsCliente]

    @transaccional
    def post(self, request):
        s = _datos(ser.SolicitudDominioSerializer, request)
        return respuesta(
            contenedor().servicio_dominios.generar_y_enviar_solicitud_xml(
                s.crear_dto(sesion_usuario(request).id_usuario)
            )
        )


# --- Soporte ---------------------------------------------------------------------------------------
class VistaValidacionTicket(VistaBase):
    permission_classes = [Autenticado]

    def post(self, request):
        s = _datos(ser.TicketSerializer, request)
        return respuesta(contenedor().servicio_soporte.validar_ticket(s.crear_dto(sesion_usuario(request).id_usuario)))


class VistaTickets(VistaBase):
    """CU-SOP-01: ``POST /tickets``."""

    permission_classes = [Autenticado]

    @transaccional
    def post(self, request):
        s = _datos(ser.TicketSerializer, request)
        resultado = contenedor().servicio_soporte.registrar_ticket(s.crear_dto(sesion_usuario(request).id_usuario))
        return respuesta(resultado, creado=True)


class VistaTicketsDiarios(VistaBase):
    """CU-SOP-02: ``GET /tickets/diarios?fecha=``."""

    permission_classes = [TieneOperacion("ATENDER_TICKETS")]

    def get(self, request):
        s = ser.FechaSerializer(data=request.query_params)
        s.is_valid(raise_exception=True)
        fecha = s.validated_data.get("fecha") or timezone.localdate()
        return respuesta(contenedor().servicio_soporte.consultar_tickets_diario(fecha))


class VistaResolver(VistaBase):
    """CU-SOP-03: ``POST /tickets/{id}/resolver``."""

    permission_classes = [TieneOperacion("ATENDER_TICKETS")]

    @transaccional
    def post(self, request, id):
        s = _datos(ser.ObservacionSerializer, request)
        return respuesta(
            contenedor().servicio_soporte.marcar_resuelto(
                id, sesion_usuario(request).id_usuario, s.validated_data["observacion"]
            )
        )


class VistaEscalar(VistaBase):
    """CU-SOP-03: ``POST /tickets/{id}/escalar``."""

    permission_classes = [TieneOperacion("ATENDER_TICKETS")]

    @transaccional
    def post(self, request, id):
        s = _datos(ser.ObservacionSerializer, request)
        return respuesta(
            contenedor().servicio_soporte.escalar_ticket(
                id, sesion_usuario(request).id_usuario, s.validated_data["observacion"]
            )
        )


# --- Migración -------------------------------------------------------------------------------------
class _VistaMigracion(VistaBase):
    permission_classes = [TieneOperacion("MIGRAR_DATOS")]


class VistaSimulacion(_VistaMigracion):
    """CU-MIG-01 fase 1: ``POST /migraciones/simulacion``."""

    @transaccional
    def post(self, request):
        return respuesta(contenedor().servicio_migracion.simular_migracion(sesion_usuario(request).id_usuario), True)


class VistaLogSimulacion(_VistaMigracion):
    def get(self, request, id):
        return respuesta(contenedor().servicio_migracion.generar_log_simulacion(id))


class VistaEjecucion(_VistaMigracion):
    """CU-MIG-01 fase 2: un proceso no ejecutable responde 200 con ``exito=false``."""

    @transaccional
    def post(self, request, id):
        return respuesta(contenedor().servicio_migracion.ejecutar_migracion(id))


class VistaReporte(_VistaMigracion):
    """Un proceso que no se ejecutó no tiene reporte: 404."""

    def get(self, request, id):
        return respuesta(contenedor().servicio_migracion.generar_reporte_final(id))


class VistaCancelacion(_VistaMigracion):
    @transaccional
    def post(self, request, id):
        return respuesta(contenedor().servicio_migracion.cancelar_migracion(id))


# --- Contingencia (RT04) ---------------------------------------------------------------------------
class VistaAlgoritmo(VistaBase):
    """``PUT /contingencia/algoritmo``."""

    permission_classes = [TieneOperacion("GESTIONAR_CONTINGENCIA")]

    def put(self, request):
        s = _datos(ser.AlgoritmoSerializer, request)
        return respuesta(contenedor().servicio_contingencia.cambiar_algoritmo_cifrado(s.validated_data["nombre"]))


class VistaSincronizacion(VistaBase):
    """``POST /contingencia/sincronizacion``. Sin ``@transaccional``: el servicio abre su propia unidad de trabajo."""

    permission_classes = [TieneOperacion("GESTIONAR_CONTINGENCIA")]

    def post(self, request):
        return respuesta(contenedor().servicio_contingencia.sincronizar_respaldo())
