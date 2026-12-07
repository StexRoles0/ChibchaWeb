"""Autenticación por sesión de Django con CSRF (D-04, D-17). ``django.contrib.auth`` no está instalado."""

from __future__ import annotations

from django.middleware.csrf import get_token
from rest_framework.authentication import BaseAuthentication, CSRFCheck
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied

from chibchaweb.servicio.errores import ContingenciaActivaError, UsuarioInactivoError
from chibchaweb.web.utilidades import CLAVE_ESTADO, CLAVE_ID, CLAVE_PENDIENTE, SesionUsuario
from config.contenedor import contenedor


class AutenticacionSesion(BaseAuthentication):
    """Lee al usuario de la sesión y exige el encabezado ``X-CSRFToken`` en los verbos que escriben.

    También exige CSRF cuando la sesión guarda un ``state`` o una identidad pendiente (callback y registro),
    porque en esos casos la cookie de sesión ya autoriza la operación.
    """

    def authenticate(self, request):
        get_token(request)  # deja la cookie csrftoken en toda respuesta para que Angular la lea
        sesion = request.session
        if CLAVE_ID in sesion:
            self._exigir_csrf(request)
            self._refrescar_empleado(request, sesion)
            return SesionUsuario(
                id_usuario=sesion[CLAVE_ID],
                tipo_usuario=sesion["tipo_usuario"],
                rol=sesion.get("rol"),
                operaciones=tuple(sesion.get("operaciones", ())),
                nombre=sesion.get("nombre", ""),
                correo=sesion.get("correo", ""),
            ), None
        if CLAVE_PENDIENTE in sesion or CLAVE_ESTADO in sesion:
            self._exigir_csrf(request)
        return None

    @staticmethod
    def _refrescar_empleado(request, sesion) -> None:
        """La baja lógica de un empleado (EMP-04) o un cambio de cargo (EMP-03) cierran su sesión: ``determinar_rol``
        devuelve el cargo vigente y falla si está inactivo (RN-05). Un cargo distinto al de la sesión obliga a
        iniciar sesión de nuevo, porque las operaciones permitidas salen del rol.

        Solo se comprueba a los empleados. Si la BD no está disponible (RT04) rigen los valores de la sesión: la
        operación pedida responderá 503 por su cuenta.
        """
        if sesion.get("tipo_usuario") != "EMPLEADO":
            return
        try:
            rol = contenedor().servicio_acceso.determinar_rol(sesion[CLAVE_ID])
        except ContingenciaActivaError:
            return
        except UsuarioInactivoError:
            request.session.flush()
            raise
        if rol != sesion.get("rol"):
            request.session.flush()
            raise AuthenticationFailed("El cargo cambió; inicie sesión de nuevo")

    def authenticate_header(self, request):
        return "Session"

    @staticmethod
    def _exigir_csrf(request) -> None:
        comprobador = CSRFCheck(lambda peticion: None)
        comprobador.process_request(request)
        motivo = comprobador.process_view(request, None, (), {})
        if motivo:
            raise PermissionDenied(f"CSRF Failed: {motivo}")
