"""Ayudas de la capa web: transacción por petición (D-11), sesión del usuario, bloqueo de acceso y flujo OAuth."""

from __future__ import annotations

import functools
import hmac
import secrets
import time
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urlencode

from django.conf import settings
from django.db import InterfaceError, OperationalError

from chibchaweb.servicio.dto import DatosCuenta
from chibchaweb.servicio.errores import AutorizacionFallidaError
from chibchaweb.transaccion import transaccion
from chibchaweb.web.errores import AccesoBloqueado

# Claves de la sesión de Django
CLAVE_ID = "id_usuario"
CLAVE_PENDIENTE = "identidad_pendiente"
CLAVE_ESTADO = "oauth_state"
CLAVE_INTENTOS = "intentos_fallidos"
CLAVE_BLOQUEO = "bloqueado_hasta"
INTENTOS_PERMITIDOS = 3  # RN-04
MINUTOS_DE_BLOQUEO = 15


def transaccional(funcion):
    """Envuelve el método de la vista en una transacción (``transaction.atomic()`` con cuenta de escrituras, D-33).

    Con la BD caída (RT04, D-30) cerrar la transacción también falla y esa ``OperationalError`` taparía la excepción
    que de verdad importa; si el cierre falla por la conexión se vuelve a lanzar la excepción original de la vista.

    Si la BD ya estaba caída y ni siquiera se puede abrir la transacción (D-27), la vista se ejecuta sin ella: sus
    lecturas salen de la memoria de la persistencia y la escritura queda respaldada por el mapeador (202).
    """

    @functools.wraps(funcion)
    def envoltura(*args, **kwargs):
        original: Exception | None = None
        ejecutada = False
        try:
            with transaccion():
                ejecutada = True
                try:
                    return funcion(*args, **kwargs)
                except Exception as exc:
                    original = exc
                    raise
        except (OperationalError, InterfaceError):
            if not ejecutada:
                return funcion(*args, **kwargs)  # no se pudo abrir la transacción: la BD está caída
            if original is None:
                raise
            raise original from None

    return envoltura


@dataclass(frozen=True)
class SesionUsuario:
    """Lo que la sesión sabe del usuario autenticado (no es una clase del modelo)."""

    id_usuario: int
    tipo_usuario: str
    rol: str | None
    operaciones: tuple[str, ...]
    nombre: str
    correo: str

    is_authenticated = True

    def permite(self, operacion: str) -> bool:
        return operacion in self.operaciones


def sesion_usuario(request) -> SesionUsuario:
    """Usuario autenticado de la petición (la autenticación por sesión lo deja en ``request.user``)."""
    return request.user


def a_json(dto: Any) -> dict[str, Any]:
    """DTO -> diccionario para JSON: sin los opcionales nulos (``[0..1]``) en ningún nivel."""

    def limpiar(valor: Any) -> Any:
        if isinstance(valor, dict):
            return {k: limpiar(v) for k, v in valor.items() if v is not None}
        if isinstance(valor, list | tuple):
            return [limpiar(v) for v in valor]
        return valor

    return limpiar(asdict(dto))


# --- Sesión ----------------------------------------------------------------------------------------
def abrir_sesion(request, id_usuario: int, tipo_usuario: str, rol: str | None, operaciones, nombre: str, correo: str):
    """Guarda al usuario en la sesión (rota la clave para evitar fijación) y descarta la identidad pendiente."""
    request.session.cycle_key()
    for clave in (CLAVE_PENDIENTE, CLAVE_ESTADO, CLAVE_INTENTOS, CLAVE_BLOQUEO):
        request.session.pop(clave, None)
    request.session.update(
        {
            CLAVE_ID: id_usuario,
            "tipo_usuario": tipo_usuario,
            "rol": rol,
            "operaciones": list(operaciones),
            "nombre": nombre,
            "correo": correo,
        }
    )


def guardar_identidad_pendiente(request, cuenta: DatosCuenta) -> None:
    """Visitante sin registrar: la identidad verificada queda en la sesión (D-04)."""
    request.session.cycle_key()
    request.session.pop(CLAVE_ESTADO, None)
    request.session[CLAVE_PENDIENTE] = {
        "identificador_externo": cuenta.identificador_externo,
        "nombre": cuenta.nombre,
        "correo": cuenta.correo,
    }


def identidad_pendiente(request) -> DatosCuenta:
    return DatosCuenta(**request.session[CLAVE_PENDIENTE])


def cerrar_sesion(request) -> None:
    request.session.flush()


# --- Bloqueo de acceso (RN-04, M-13): tres intentos fallidos en la misma sesión ------------------------
def exigir_acceso_libre(request) -> None:
    hasta = request.session.get(CLAVE_BLOQUEO)
    if hasta is None:
        return
    if time.time() < hasta:
        raise AccesoBloqueado("Acceso bloqueado por tres intentos fallidos; intente de nuevo en unos minutos")
    request.session.pop(CLAVE_BLOQUEO, None)
    request.session.pop(CLAVE_INTENTOS, None)


def registrar_intento_fallido(request) -> None:
    """Suma un intento; al tercero bloquea la sesión 15 minutos y responde 403 ``ACCESO_BLOQUEADO``."""
    intentos = request.session.get(CLAVE_INTENTOS, 0) + 1
    request.session[CLAVE_INTENTOS] = intentos
    if intentos >= INTENTOS_PERMITIDOS:
        request.session[CLAVE_BLOQUEO] = time.time() + MINUTOS_DE_BLOQUEO * 60
        raise AccesoBloqueado("Acceso bloqueado por tres intentos fallidos; intente de nuevo en 15 minutos")


# --- OAuth ---------------------------------------------------------------------------------------
def nuevo_estado(request) -> str:
    """Genera el ``state`` de un solo uso y lo guarda en la sesión."""
    estado = secrets.token_urlsafe(32)
    request.session[CLAVE_ESTADO] = estado
    return estado


def consumir_estado(request, recibido: str) -> None:
    """Compara el ``state`` con el de la sesión y lo descarta; si no coincide, 401 AUTORIZACION_FALLIDA."""
    esperado = request.session.pop(CLAVE_ESTADO, None)
    if not esperado or not hmac.compare_digest(esperado.encode(), recibido.encode()):
        raise AutorizacionFallidaError("El estado de la solicitud de acceso no coincide")


def url_de_autorizacion(estado: str, correo: str | None) -> str:
    """URL a la que va el navegador. Sin PKCE: el intercambio lo hace un cliente confidencial."""
    if settings.SIMULAR_EXTERNOS:
        return "/auth/callback?" + urlencode({"code": f"dev:{correo}", "state": estado}, safe=":@")
    parametros = {
        "client_id": settings.OIDC_CLIENT_ID,
        "redirect_uri": settings.OIDC_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "state": estado,
    }
    return f"{settings.OIDC_AUTHORIZATION_URL}?{urlencode(parametros)}"
