"""Sincronización automática del respaldo de contingencia (RT04, D-26 (3)).

Un hilo daemon del proceso web (arrancado desde ``config/wsgi.py``) llama cada minuto a
``ServicioContingencia.sincronizar_respaldo`` si hay pendientes. Vive en el proceso web porque el algoritmo activo
está en su memoria. Con la BD caída registra una línea y reintenta en el ciclo siguiente.
"""

from __future__ import annotations

import logging
import threading

from django.db import close_old_connections

from config.contenedor import contenedor

INTERVALO_SEGUNDOS = 60.0

_registro = logging.getLogger(__name__)
_hilo: threading.Thread | None = None
_arranque = threading.Lock()


def ejecutar_ciclo() -> None:
    """Un ciclo: si hay pendientes, sincroniza. Nunca lanza: un fallo se registra en una línea y se reintenta."""
    try:
        close_old_connections()
        c = contenedor()
        if not c.gestor.recuperar_pendientes():
            return
        resultado = c.servicio_contingencia.sincronizar_respaldo()
        if resultado.exito:
            _registro.info("Sincronización automática: %s", resultado.mensaje)
        else:
            _registro.warning("Sincronización automática sin éxito: %s", resultado.mensaje)
    except Exception as error:
        detalle = str(error).strip().splitlines()
        _registro.warning(
            "Sincronización automática pospuesta (%s%s); se reintenta en el siguiente ciclo",
            type(error).__name__,
            f": {detalle[0]}" if detalle else "",
        )
    finally:
        try:
            close_old_connections()
        except Exception:  # pragma: no cover - la conexión ya estaba rota
            pass


def iniciar_hilo(intervalo: float = INTERVALO_SEGUNDOS) -> threading.Thread:
    """Arranca (una sola vez por proceso) el hilo daemon que ejecuta un ciclo cada ``intervalo`` segundos."""
    global _hilo
    with _arranque:
        if _hilo is not None and _hilo.is_alive():
            return _hilo
        contenedor()  # se arma aquí, en el hilo principal: un solo gestor por proceso

        def bucle() -> None:
            while True:
                threading.Event().wait(intervalo)
                ejecutar_ciclo()

        _hilo = threading.Thread(target=bucle, name="sincronizacion-respaldo", daemon=True)
        _hilo.start()
        return _hilo
