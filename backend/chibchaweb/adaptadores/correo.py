"""Adaptador del servicio de correo electrónico (Notificador): envía el mensaje por SMTP."""

from __future__ import annotations

import smtplib
from collections.abc import Callable
from email.message import EmailMessage

from chibchaweb.adaptadores._http import TIEMPO_ESPERA, exigir_texto
from chibchaweb.dominio._comun import es_correo
from chibchaweb.dominio.errores import ValidacionError
from chibchaweb.dominio.integraciones import Notificador

_PUERTO_SMTP = 25


class AdaptadorCorreo(Notificador):
    """``servidor_correo`` es ``host`` o ``host:puerto``. ``fabrica_smtp`` solo se usa en pruebas."""

    def __init__(
        self,
        servidor_correo: str,
        remitente: str,
        fabrica_smtp: Callable[[str, int], smtplib.SMTP] | None = None,
    ):
        self._servidor_correo = exigir_texto(servidor_correo, "servidorCorreo")
        self._remitente = exigir_texto(remitente, "remitente").lower()
        if not es_correo(self._remitente):
            raise ValidacionError("remitente", "El remitente debe ser un correo válido")
        self._fabrica_smtp = fabrica_smtp or (lambda host, puerto: smtplib.SMTP(host, puerto, timeout=TIEMPO_ESPERA))

    @property
    def servidor_correo(self) -> str:
        return self._servidor_correo

    @property
    def remitente(self) -> str:
        return self._remitente

    def notificar(self, destinatario: str, asunto: str, mensaje: str) -> bool:
        """Envía el mensaje; ``False`` si el destinatario no es válido o el servidor no lo entrega."""
        destino = (destinatario or "").strip()
        if not es_correo(destino):
            return False
        correo = EmailMessage()
        correo["From"] = self._remitente
        correo["To"] = destino
        correo["Subject"] = (asunto or "").replace("\r", " ").replace("\n", " ")
        correo.set_content(mensaje or "")
        host, _, puerto = self._servidor_correo.partition(":")
        try:
            with self._fabrica_smtp(host, int(puerto) if puerto else _PUERTO_SMTP) as servidor:
                servidor.send_message(correo)
        except (OSError, smtplib.SMTPException, ValueError):
            return False
        return True
