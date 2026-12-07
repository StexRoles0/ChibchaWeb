"""Respaldo y contingencia (RT04): gestor, estrategias de cifrado y medio de respaldo.

Único módulo del dominio que puede usar ``cryptography``. Formato de cada algoritmo (D-07, I-20):
``base64(nonce ‖ cifrado ‖ tag)``. Camellia y Twofish usan Encrypt-then-MAC con HMAC-SHA256 y
subclaves derivadas con HKDF-SHA256 de la clave de 32 bytes.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import os
import threading
from abc import ABC, abstractmethod
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, padding
from cryptography.hazmat.primitives.ciphers import Cipher, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from chibchaweb.dominio import _twofish
from chibchaweb.dominio.errores import ReglaNegocioError, ValidacionError

try:  # cryptography ≥ 43 movió Camellia a "decrepit"
    from cryptography.hazmat.decrepit.ciphers.algorithms import Camellia as _Camellia
except ImportError:  # pragma: no cover
    from cryptography.hazmat.primitives.ciphers.algorithms import Camellia as _Camellia

_TAM_TAG_HMAC = 32


# --------------------------------------------------------------------------------------------------
# Auxiliares privados
# --------------------------------------------------------------------------------------------------


def _exigir_clave(clave: bytes) -> bytes:
    if not isinstance(clave, bytes | bytearray) or len(clave) != 32:
        raise ValidacionError("clave", "La clave de cifrado debe tener 32 bytes")
    return bytes(clave)


def _derivar(clave: bytes, contexto: bytes) -> tuple[bytes, bytes]:
    """Deriva una subclave de cifrado y otra de autenticación (HKDF-SHA256)."""
    material = HKDF(algorithm=hashes.SHA256(), length=64, salt=None, info=contexto).derive(clave)
    return material[:32], material[32:]


def _a_texto(datos: bytes) -> str:
    return base64.b64encode(datos).decode("ascii")


def _de_texto(contenido: str, minimo: int) -> bytes:
    try:
        datos = base64.b64decode(contenido.encode("ascii"), validate=True)
    except (binascii.Error, UnicodeEncodeError, AttributeError) as exc:
        raise ReglaNegocioError("El contenido cifrado no es base64 válido") from exc
    if len(datos) < minimo:
        raise ReglaNegocioError("El contenido cifrado está incompleto")
    return datos


def _etiqueta(clave_mac: bytes, datos: bytes) -> bytes:
    return hmac.new(clave_mac, datos, hashlib.sha256).digest()


def _verificar_etiqueta(clave_mac: bytes, datos: bytes, tag: bytes) -> None:
    if not hmac.compare_digest(_etiqueta(clave_mac, datos), tag):
        raise ReglaNegocioError("El contenido cifrado fue alterado o la clave no corresponde")


def _abrir_aead(aead: AESGCM | ChaCha20Poly1305, contenido: str) -> str:
    datos = _de_texto(contenido, 12 + 16)
    try:
        return aead.decrypt(datos[:12], datos[12:], None).decode("utf-8")
    except InvalidTag as exc:
        raise ReglaNegocioError("El contenido cifrado fue alterado o la clave no corresponde") from exc


# --------------------------------------------------------------------------------------------------
# Estrategias de cifrado
# --------------------------------------------------------------------------------------------------


class AlgoritmoCifrado(ABC):
    """Estrategia de cifrado; el algoritmo activo se elige en tiempo de ejecución (Strategy)."""

    @abstractmethod
    def nombre(self) -> str:
        """Nombre del algoritmo."""

    @abstractmethod
    def cifrar(self, contenido: str) -> str:
        """Cifra el contenido."""

    @abstractmethod
    def descifrar(self, contenido: str) -> str:
        """Descifra el contenido."""


class CifradoAES(AlgoritmoCifrado):
    """AES-256-GCM."""

    def __init__(self, clave: bytes):
        self._aead = AESGCM(_derivar(_exigir_clave(clave), b"chibchaweb-aes")[0])

    def nombre(self) -> str:
        return "AES"

    def cifrar(self, contenido: str) -> str:
        nonce = os.urandom(12)
        return _a_texto(nonce + self._aead.encrypt(nonce, contenido.encode("utf-8"), None))

    def descifrar(self, contenido: str) -> str:
        return _abrir_aead(self._aead, contenido)


class CifradoChaCha20(AlgoritmoCifrado):
    """ChaCha20-Poly1305."""

    def __init__(self, clave: bytes):
        self._aead = ChaCha20Poly1305(_derivar(_exigir_clave(clave), b"chibchaweb-chacha20")[0])

    def nombre(self) -> str:
        return "ChaCha20"

    def cifrar(self, contenido: str) -> str:
        nonce = os.urandom(12)
        return _a_texto(nonce + self._aead.encrypt(nonce, contenido.encode("utf-8"), None))

    def descifrar(self, contenido: str) -> str:
        return _abrir_aead(self._aead, contenido)


class CifradoCamellia(AlgoritmoCifrado):
    """Camellia-256-CBC con relleno PKCS7 + HMAC-SHA256."""

    def __init__(self, clave: bytes):
        self._clave_cifrado, self._clave_mac = _derivar(_exigir_clave(clave), b"chibchaweb-camellia")

    def nombre(self) -> str:
        return "Camellia"

    def cifrar(self, contenido: str) -> str:
        iv = os.urandom(16)
        relleno = padding.PKCS7(128).padder()
        datos = relleno.update(contenido.encode("utf-8")) + relleno.finalize()
        cifrador = Cipher(_Camellia(self._clave_cifrado), modes.CBC(iv)).encryptor()
        cuerpo = iv + cifrador.update(datos) + cifrador.finalize()
        return _a_texto(cuerpo + _etiqueta(self._clave_mac, cuerpo))

    def descifrar(self, contenido: str) -> str:
        datos = _de_texto(contenido, 16 + 16 + _TAM_TAG_HMAC)
        cuerpo, tag = datos[:-_TAM_TAG_HMAC], datos[-_TAM_TAG_HMAC:]
        _verificar_etiqueta(self._clave_mac, cuerpo, tag)
        if (len(cuerpo) - 16) % 16:
            raise ReglaNegocioError("El contenido cifrado está incompleto")
        descifrador = Cipher(_Camellia(self._clave_cifrado), modes.CBC(cuerpo[:16])).decryptor()
        plano = descifrador.update(cuerpo[16:]) + descifrador.finalize()
        quitar = padding.PKCS7(128).unpadder()
        return (quitar.update(plano) + quitar.finalize()).decode("utf-8")


class CifradoTwofish(AlgoritmoCifrado):
    """Twofish-256-CTR + HMAC-SHA256 (bloque Twofish en Python puro, D-20)."""

    def __init__(self, clave: bytes):
        clave_cifrado, self._clave_mac = _derivar(_exigir_clave(clave), b"chibchaweb-twofish")
        self._clave = _twofish.ClaveTwofish(clave_cifrado)

    def nombre(self) -> str:
        return "Twofish"

    def cifrar(self, contenido: str) -> str:
        nonce = os.urandom(16)
        cuerpo = nonce + _twofish.flujo_ctr(self._clave, nonce, contenido.encode("utf-8"))
        return _a_texto(cuerpo + _etiqueta(self._clave_mac, cuerpo))

    def descifrar(self, contenido: str) -> str:
        datos = _de_texto(contenido, 16 + _TAM_TAG_HMAC)
        cuerpo, tag = datos[:-_TAM_TAG_HMAC], datos[-_TAM_TAG_HMAC:]
        _verificar_etiqueta(self._clave_mac, cuerpo, tag)
        return _twofish.flujo_ctr(self._clave, cuerpo[:16], cuerpo[16:]).decode("utf-8")


# --------------------------------------------------------------------------------------------------
# Medios de respaldo
# --------------------------------------------------------------------------------------------------


class MedioRespaldo(ABC):
    """Medio donde se guarda el respaldo de contingencia; separa al gestor del medio concreto."""

    @abstractmethod
    def escribir(self, registro: str) -> None:
        """Escribe un registro."""

    @abstractmethod
    def leer_pendientes(self) -> list[str]:
        """Lee los registros pendientes."""

    @abstractmethod
    def disponible(self) -> bool:
        """Indica si el medio puede escribirse."""

    @abstractmethod
    def limpiar(self) -> None:
        """Elimina los registros sincronizados."""


class ArchivoPlano(MedioRespaldo):
    """Escribe una línea por evento en un archivo plano del volumen persistente."""

    def __init__(self, ruta: str):
        if not (ruta or "").strip():
            raise ValidacionError("ruta", "La ruta del archivo de respaldo es obligatoria")
        self._ruta = ruta

    @property
    def ruta(self) -> str:
        return self._ruta

    def escribir(self, registro: str) -> None:
        if "\n" in registro or "\r" in registro:
            raise ValidacionError("registro", "Un registro de respaldo no puede tener saltos de línea")
        ruta = Path(self._ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(ruta, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)  # solo el propietario
        with os.fdopen(descriptor, "a", encoding="utf-8") as archivo:
            archivo.write(registro + "\n")
            archivo.flush()
            os.fsync(archivo.fileno())

    def leer_pendientes(self) -> list[str]:
        ruta = Path(self._ruta)
        if not ruta.exists():
            return []
        return [linea for linea in ruta.read_text(encoding="utf-8").splitlines() if linea.strip()]

    def disponible(self) -> bool:
        ruta = Path(self._ruta)
        if ruta.exists():
            return ruta.is_file() and os.access(ruta, os.W_OK)
        padre = ruta.parent
        while not padre.exists() and padre != padre.parent:
            padre = padre.parent
        return padre.is_dir() and os.access(padre, os.W_OK)

    def limpiar(self) -> None:
        ruta = Path(self._ruta)
        if ruta.exists():
            ruta.write_text("", encoding="utf-8")


# --------------------------------------------------------------------------------------------------
# Gestor
# --------------------------------------------------------------------------------------------------


class GestorContingencia:
    """Respalda en un medio las escrituras que fallan porque la BD no está disponible (RT04).

    Mantiene solo la estrategia de cifrado activa (Strategy): el medio siempre queda cifrado con un único algoritmo
    y su primera línea (la cabecera) guarda el nombre de ese algoritmo.

    Es compartido por los hilos de las peticiones y por el de la sincronización automática (D-26 (4)): un cerrojo
    privado serializa ``respaldar``, ``cambiar_algoritmo``, ``recuperar_pendientes`` y ``confirmar_sincronizacion``.
    """

    _CABECERA = "#ALGORITMO "

    def __init__(self, algoritmo: AlgoritmoCifrado, medio: MedioRespaldo):
        if algoritmo is None:
            raise ValidacionError("algoritmo", "El algoritmo de cifrado es obligatorio")
        if medio is None:
            raise ValidacionError("medio", "El medio de respaldo es obligatorio")
        self._algoritmo = algoritmo
        self._medio = medio
        self._cerrojo = threading.RLock()
        # Cuántos eventos devolvió el último ``recuperar_pendientes``: son los únicos que confirma la sincronización.
        # Los eventos solo se agregan al final y ``cambiar_algoritmo`` reescribe en el mismo orden, así que son
        # siempre los primeros del medio.
        self._recuperados = 0

    @property
    def algoritmo(self) -> AlgoritmoCifrado:
        return self._algoritmo

    @property
    def medio(self) -> MedioRespaldo:
        return self._medio

    def cambiar_algoritmo(self, nuevo: AlgoritmoCifrado) -> bool:
        """Activa ``nuevo`` y vuelve a cifrar con él los registros pendientes (RN-36); ``False`` si falla.

        Si falla, el medio y el algoritmo activo quedan como estaban.
        """
        if nuevo is None:
            return False
        with self._cerrojo:
            try:
                _, cuerpo = self._leer()
                originales = self._medio.leer_pendientes()
                recifrados = [nuevo.cifrar(self._algoritmo.descifrar(linea)) for linea in cuerpo]
                if recifrados:
                    self._reescribir([self._CABECERA + nuevo.nombre(), *recifrados], originales)
            except Exception:
                return False
            self._algoritmo = nuevo
            return True

    def respaldar(self, tipo_evento: str, contenido: str) -> bool:
        """Cifra ``tipo_evento|contenido`` con el algoritmo activo y lo escribe en el medio.

        Devuelve ``False`` si el medio no está disponible (o quedó cifrado con otro algoritmo).
        """
        tipo = (tipo_evento or "").strip()
        if not tipo or "|" in tipo:
            raise ValidacionError("tipoEvento", "El tipo de evento es obligatorio y no admite '|'")
        with self._cerrojo:
            try:
                if not self._medio.disponible():
                    return False
                cabecera, cuerpo = self._leer()
                if cabecera is None and not cuerpo:
                    self._medio.escribir(self._CABECERA + self._algoritmo.nombre())
                elif cabecera is not None and cabecera != self._algoritmo.nombre():
                    return False
                self._medio.escribir(self._algoritmo.cifrar(f"{tipo}|{contenido}"))
            except OSError:
                return False
            return True

    def recuperar_pendientes(self) -> list[str]:
        """Lee y descifra los registros pendientes, en el orden escrito (RN-37).

        Cada elemento devuelto tiene la forma ``tipo_evento|contenido``.
        """
        with self._cerrojo:
            cabecera, cuerpo = self._leer()
            if cabecera is not None and cabecera != self._algoritmo.nombre():
                raise ReglaNegocioError(f"El respaldo está cifrado con {cabecera} y el algoritmo activo es otro")
            eventos = [self._algoritmo.descifrar(linea) for linea in cuerpo]
            self._recuperados = len(eventos)
            return eventos

    def confirmar_sincronizacion(self) -> bool:
        """Quita del medio los eventos que devolvió el último ``recuperar_pendientes``; ``False`` si falla.

        Conserva los que llegaron después (D-26 (4)); si no quedó ninguno, vacía el medio.
        """
        with self._cerrojo:
            try:
                lineas = self._medio.leer_pendientes()
                cabecera = lineas[0] if lineas and lineas[0].startswith(self._CABECERA) else None
                cuerpo = lineas[1:] if cabecera is not None else lineas
                resto = cuerpo[self._recuperados :]
                if resto:
                    self._reescribir([cabecera, *resto] if cabecera is not None else resto, lineas)
                else:
                    self._medio.limpiar()
            except OSError:
                return False
            self._recuperados = 0
            return True

    # --- auxiliares ---------------------------------------------------------------------------
    def _leer(self) -> tuple[str | None, list[str]]:
        """Separa la cabecera (algoritmo con que se cifró el medio) de los registros."""
        lineas = self._medio.leer_pendientes()
        if lineas and lineas[0].startswith(self._CABECERA):
            return lineas[0][len(self._CABECERA) :], lineas[1:]
        return None, lineas

    def _reescribir(self, lineas: list[str], originales: list[str]) -> None:
        """Reemplaza el contenido del medio; si algo falla a medias, deja de nuevo las líneas originales."""
        self._medio.limpiar()
        try:
            for linea in lineas:
                self._medio.escribir(linea)
        except Exception:
            self._medio.limpiar()
            for linea in originales:
                self._medio.escribir(linea)
            raise
