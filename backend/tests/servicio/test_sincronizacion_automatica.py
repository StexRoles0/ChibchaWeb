"""RN-38 (D-26): un ciclo de la sincronización automática. No arranca el hilo: prueba la función de un ciclo."""

import logging

from chibchaweb.dominio.respaldo import ArchivoPlano, CifradoAES, GestorContingencia
from config import sincronizacion


class _Contenedor:
    def __init__(self, gestor, servicio):
        self.gestor = gestor
        self.servicio_contingencia = servicio


class _Servicio:
    def __init__(self, error=None):
        self.llamadas = 0
        self._error = error

    def sincronizar_respaldo(self):
        self.llamadas += 1
        if self._error:
            raise self._error
        from chibchaweb.servicio.dto import ResultadoOperacion

        return ResultadoOperacion(exito=True, mensaje="ok", en_contingencia=False)


def _preparar(monkeypatch, tmp_path, servicio, pendientes):
    gestor = GestorContingencia(CifradoAES(bytes(range(32))), ArchivoPlano(str(tmp_path / "r.log")))
    if pendientes:
        gestor.respaldar("Ticket.insertar", "{}")
    monkeypatch.setattr(sincronizacion, "contenedor", lambda: _Contenedor(gestor, servicio))
    monkeypatch.setattr(sincronizacion, "close_old_connections", lambda: None)


def test_rn38_sin_pendientes_el_ciclo_no_sincroniza(monkeypatch, tmp_path):
    servicio = _Servicio()
    _preparar(monkeypatch, tmp_path, servicio, pendientes=False)
    sincronizacion.ejecutar_ciclo()
    assert servicio.llamadas == 0


def test_rn38_con_pendientes_el_ciclo_sincroniza(monkeypatch, tmp_path):
    servicio = _Servicio()
    _preparar(monkeypatch, tmp_path, servicio, pendientes=True)
    sincronizacion.ejecutar_ciclo()
    assert servicio.llamadas == 1


def test_rn38_con_la_bd_caida_el_ciclo_registra_una_linea_sin_traza(monkeypatch, tmp_path, caplog):
    servicio = _Servicio(error=ConnectionError("la BD no responde"))
    _preparar(monkeypatch, tmp_path, servicio, pendientes=True)
    with caplog.at_level(logging.WARNING, logger=sincronizacion.__name__):
        sincronizacion.ejecutar_ciclo()  # no lanza
    assert len(caplog.records) == 1 and caplog.records[0].exc_info is None
    assert "ConnectionError" in caplog.text
