"""Auxiliares compartidos por las implementaciones (privados del paquete, fuera del modelo).

No contienen reglas de negocio: arman los DTO de resultado y piden al dominio que evalúe cada campo
(``Direccion.validar``, ``Franquicia.reconoce_numero``, ``TarjetaCredito.esta_vigente``, los constructores del dominio),
para poder decir ``"campo: mensaje"`` en ``ResultadoValidacion.errores``.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from chibchaweb.dominio.cuentas import Direccion, Empleado, Franquicia, MedioPago, Rol, TarjetaCredito
from chibchaweb.dominio.errores import NoEncontradoError, ValidacionError
from chibchaweb.dominio.hospedaje import Plataforma, SitioWeb
from chibchaweb.dominio.integraciones import ValidadorMedioPago
from chibchaweb.dominio.repositorios import RepositorioCatalogo
from chibchaweb.servicio._tiempo import ZONA
from chibchaweb.servicio.dto import DatosPago, DatosPerfil, ResultadoOperacion, ResultadoValidacion

SUFIJO_SUBDOMINIO = ".chibchaweb.co"  # RN-12
PAIS = "Colombia"  # D-14
MENSAJE_CONTINGENCIA = "Solicitud recibida; se aplicará al restablecerse el servicio"


# --------------------------------------------------------------------------------------------------
# Resultados
# --------------------------------------------------------------------------------------------------


def exito(mensaje: str, id_generado: int | None = None) -> ResultadoOperacion:
    return ResultadoOperacion(True, mensaje, id_generado)


def fallo(mensaje: str) -> ResultadoOperacion:
    return ResultadoOperacion(False, mensaje)


def en_contingencia() -> ResultadoOperacion:
    return ResultadoOperacion(True, MENSAJE_CONTINGENCIA, None, True)


def validacion(errores: list[str]) -> ResultadoValidacion:
    return ResultadoValidacion(not errores, tuple(errores))


def a_fila(*valores: Any) -> str:
    """Una fila de ``ResultadoConsulta.registros``: campos separados por ``|``; los booleanos en minúscula."""
    return "|".join(str(v).lower() if isinstance(v, bool) else ("" if v is None else str(v)) for v in valores)


def a_campos(pares: list[tuple[str, Any]]) -> tuple[str, ...]:
    """Líneas ``"clave: valor"`` de ``ResultadoConsulta.detalle_registro``."""
    return tuple(
        f"{clave}: {'' if valor is None else str(valor).lower() if isinstance(valor, bool) else valor}"
        for clave, valor in pares
    )


def fecha_hora(valor: datetime) -> str:
    return valor.astimezone(ZONA).isoformat(timespec="minutes")


# --------------------------------------------------------------------------------------------------
# Validaciones por campo (delegan en el dominio)
# --------------------------------------------------------------------------------------------------


def errores_de_campos(construir: Callable[..., object], reales: dict[str, Any], validos: dict[str, Any]) -> list[str]:
    """Construye el objeto del dominio con un solo campo real a la vez (los demás con un valor válido) y recoge
    el ``ValidacionError`` de cada uno como ``"campo: mensaje"``."""
    errores = []
    for campo, valor in reales.items():
        try:
            construir(**{**validos, campo: valor})
        except ValidacionError as error:
            errores.append(f"{campo}: {error.mensaje}")
    return errores


def _empleado_de_prueba(**campos: Any) -> Empleado:
    return Empleado(campos["nombre"], campos["correo"], campos["telefono"], campos["documento"], Rol("x"))


_VALIDOS_USUARIO = {"nombre": "x", "correo": "a@b.co", "telefono": "", "documento": "1"}


def errores_de_usuario(**reales: str) -> list[str]:
    """Nombre, correo, teléfono y documento según las reglas de ``Usuario`` y ``Empleado``."""
    return errores_de_campos(_empleado_de_prueba, reales, _VALIDOS_USUARIO)


def errores_de_direccion(sufijo: str, linea: str, ciudad: str, codigo_postal: str) -> list[str]:
    """``sufijo`` es ``Residencia`` o ``Facturacion``. ``Direccion.validar`` evalúa la dirección completa, así que
    cada campo se prueba con los otros en un valor válido."""
    errores = []
    if not Direccion(linea, "Bogotá", "110111", PAIS).validar():
        errores.append(f"linea{sufijo}: La dirección es obligatoria (máximo 150 caracteres)")
    if not Direccion("x", ciudad, "110111", PAIS).validar():
        errores.append(f"ciudad{sufijo}: La ciudad es obligatoria (máximo 80 caracteres)")
    if not Direccion("x", "Bogotá", codigo_postal, PAIS).validar():
        errores.append(f"codigoPostal{sufijo}: El código postal debe ser alfanumérico de 4 a 10 caracteres")
    return errores


def subdominio_de(sitio: str | None) -> str:
    nombre = (sitio or "").strip().lower().removesuffix(SUFIJO_SUBDOMINIO)
    return f"{nombre}{SUFIJO_SUBDOMINIO}"


def nombre_de_sitio(subdominio: str) -> str:
    return subdominio.removesuffix(SUFIJO_SUBDOMINIO)


def plataforma_de(valor: str | None) -> Plataforma | None:
    try:
        return Plataforma((valor or "").strip().upper())
    except ValueError:
        return None


def errores_de_perfil(datos: DatosPerfil) -> list[str]:
    """Teléfono, residencia, sitio y plataforma (nombre y correo no se editan)."""
    errores = errores_de_usuario(telefono=datos.telefono)
    errores += errores_de_direccion(
        "Residencia", datos.linea_residencia, datos.ciudad_residencia, datos.codigo_postal_residencia
    )
    plataforma = plataforma_de(datos.plataforma)
    if plataforma is None:
        errores.append("plataforma: La plataforma debe ser WINDOWS o UNIX")
    try:
        SitioWeb(subdominio_de(datos.sitio), plataforma or Plataforma.UNIX)
    except ValidacionError as error:
        errores.append(f"sitio: {error.mensaje}")
    return errores


class _AceptaTodo(ValidadorMedioPago):
    """Validador local para aislar las reglas de formato de ``TarjetaCredito.validar`` de la verificación externa."""

    def verificar(self, medio: MedioPago) -> bool:
        return True


def buscar_franquicia(catalogo: RepositorioCatalogo, nombre: str) -> Franquicia | None:
    try:
        return catalogo.buscar_franquicia((nombre or "").strip().upper())
    except NoEncontradoError:
        return None


def tarjeta_de(datos: DatosPago, franquicia: Franquicia, id: int | None = None) -> TarjetaCredito:
    return TarjetaCredito(datos.numero_tarjeta, datos.vencimiento, franquicia, datos.codigo_seguridad, id)  # type: ignore[arg-type]


_SIN_RESOLVER: Any = object()


def errores_de_pago(
    datos: DatosPago,
    catalogo: RepositorioCatalogo,
    validador: ValidadorMedioPago,
    franquicia: Franquicia | None = _SIN_RESOLVER,
) -> list[str]:
    """Dirección de facturación y tarjeta, incluida la verificación externa (RN-08, RN-09).

    Si quien llama ya buscó la franquicia en el catálogo (D-27), la pasa para no leerla otra vez.
    """
    errores = errores_de_direccion(
        "Facturacion", datos.linea_facturacion, datos.ciudad_facturacion, datos.codigo_postal_facturacion
    )
    if franquicia is _SIN_RESOLVER:
        franquicia = buscar_franquicia(catalogo, datos.franquicia)
    if franquicia is None:
        errores.append("franquicia: La franquicia debe ser VISA, MASTERCARD o DINERS")
    elif not franquicia.reconoce_numero(datos.numero_tarjeta):
        errores.append(f"numeroTarjeta: El número no corresponde a una tarjeta {franquicia.nombre}")
    if datos.vencimiento is None:
        errores.append("vencimiento: La fecha de vencimiento es obligatoria")
    elif franquicia is not None and not tarjeta_de(datos, franquicia).esta_vigente():
        errores.append("vencimiento: La tarjeta está vencida")
    if franquicia is not None and not _codigo_valido(datos.codigo_seguridad, franquicia):
        errores.append("codigoSeguridad: El código de seguridad debe tener 3 o 4 dígitos")
    if errores or franquicia is None:
        return errores
    if not tarjeta_de(datos, franquicia).validar(validador):  # el código se descarta dentro de validar
        errores.append("numeroTarjeta: El validador de tarjetas rechazó el medio de pago")
    return errores


def _codigo_valido(codigo: str, franquicia: Franquicia) -> bool:
    """Regla del código de seguridad de ``TarjetaCredito.validar`` aislada: los demás datos son de ejemplo y el
    validador externo acepta todo."""
    ejemplo = _NUMEROS_DE_EJEMPLO.get(franquicia.nombre, "4242424242424242")
    return TarjetaCredito(ejemplo, _VENCIMIENTO_LEJANO, franquicia, codigo).validar(_AceptaTodo())


_VENCIMIENTO_LEJANO = date(2099, 12, 1)
_NUMEROS_DE_EJEMPLO = {"VISA": "4242424242424242", "MASTERCARD": "5555555555554444", "DINERS": "30569309025904"}
