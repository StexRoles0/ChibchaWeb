"""Contingencia (RT04): algoritmo de cifrado activo y sincronización del respaldo.

Las dos operaciones las llama el sistema, no un actor (D-26): el algoritmo cambia al azar tras cada evento respaldado y
la sincronización corre cada minuto."""

from __future__ import annotations

import logging
from collections.abc import Sequence

from chibchaweb.dominio.errores import ContingenciaActivaError, ErrorDominio
from chibchaweb.dominio.repositorios import (
    RepositorioComision,
    RepositorioSolicitudDominio,
    RepositorioSuscripcion,
    RepositorioTicket,
    RepositorioUsuario,
    UnidadDeTrabajo,
)
from chibchaweb.dominio.respaldo import AlgoritmoCifrado, GestorContingencia
from chibchaweb.servicio.dto import ResultadoOperacion
from chibchaweb.servicio.implementaciones._comun import exito, fallo
from chibchaweb.servicio.interfaces import ServicioContingencia

_registro = logging.getLogger(__name__)


class ServicioContingenciaImpl(ServicioContingencia):
    def __init__(
        self,
        gestor: GestorContingencia,
        algoritmos: Sequence[AlgoritmoCifrado],
        usuarios: RepositorioUsuario,
        suscripciones: RepositorioSuscripcion,
        comisiones: RepositorioComision,
        solicitudes: RepositorioSolicitudDominio,
        tickets: RepositorioTicket,
        unidad_de_trabajo: UnidadDeTrabajo,
    ):
        self._gestor = gestor
        self._algoritmos = list(algoritmos)
        self._repositorios = {
            "Usuario": usuarios,
            "Suscripcion": suscripciones,
            "Comision": comisiones,
            "SolicitudDominio": solicitudes,
            "Ticket": tickets,
        }
        self._unidad = unidad_de_trabajo

    def cambiar_algoritmo_cifrado(self, nombre: str) -> ResultadoOperacion:
        """RT04 (RN-36). Vuelve a cifrar los pendientes con el nuevo algoritmo."""
        buscado = (nombre or "").strip().lower()
        algoritmo = next((a for a in self._algoritmos if a.nombre().lower() == buscado), None)
        if algoritmo is None:
            return fallo(f"El algoritmo {nombre!r} no existe; use AES, ChaCha20, Camellia o Twofish")
        if not self._gestor.cambiar_algoritmo(algoritmo):
            return fallo("No se pudo cambiar el algoritmo; el respaldo y el algoritmo activo quedaron como estaban")
        return exito(f"Algoritmo de cifrado activo: {algoritmo.nombre()}")

    def sincronizar_respaldo(self) -> ResultadoOperacion:
        """RT04 (RN-37). Reinserta los eventos en orden dentro de una unidad de trabajo; si uno falla se revierte todo
        y no se limpia el respaldo. Con la BD caída falla la propia unidad, el respaldo queda intacto y
        el llamador reintenta en el siguiente ciclo."""
        try:
            pendientes = self._gestor.recuperar_pendientes()
        except ErrorDominio as error:
            return fallo(error.mensaje)
        total = len(pendientes)
        if total == 0:
            return exito("No hay eventos pendientes de sincronizar")
        self._unidad.iniciar()
        procesados = 0
        motivo = ""
        try:
            for evento in pendientes:
                tipo, _, contenido = evento.partition("|")
                repositorio = self._repositorios.get(tipo.partition(".")[0])
                if repositorio is None or not repositorio.restaurar(contenido):
                    motivo = f"el evento {procesados + 1} ({tipo}) no pudo restaurarse"
                    break
                procesados += 1
        except ContingenciaActivaError:
            self._revertir()
            raise
        except Exception:
            self._revertir()
            raise
        if motivo:
            self._revertir()
            return fallo(
                f"La sincronización se detuvo: {motivo}. Alcanzó {procesados} de {total}; se revirtió todo y el "
                "respaldo se conserva"
            )
        self._unidad.confirmar()
        if not self._gestor.confirmar_sincronizacion():
            return fallo(
                f"Se sincronizaron {total} eventos, pero no se pudo limpiar el respaldo; revíselo antes de volver a "
                "sincronizar"
            )
        return exito(f"Se sincronizaron {total} eventos")

    def _revertir(self) -> None:
        try:
            self._unidad.revertir()
        except Exception:
            _registro.exception("No se pudo revertir la sincronización")
