"""MapeadorTicket: agregado Ticket con sus movimientos."""

from __future__ import annotations

from datetime import date
from typing import Any

from django.db import transaction
from django.db.models import Q

from chibchaweb.dominio.errores import NoEncontradoError, ValidacionError
from chibchaweb.dominio.repositorios import RepositorioTicket
from chibchaweb.dominio.respaldo import GestorContingencia
from chibchaweb.dominio.soporte import CategoriaTicket, EstadoTicket, MovimientoTicket, Ticket
from chibchaweb.persistencia.mapeadores._cargador import Cargador
from chibchaweb.persistencia.mapeadores.base import (
    Mapeador,
    a_fecha_hora,
    a_json,
    actualizado,
    de_json,
    iso,
    rango_del_dia,
    traducir_fallas_de_lectura,
    traducir_restauracion,
)
from chibchaweb.persistencia.modelos_orm import MovimientoTicketOrm, TicketOrm


@traducir_fallas_de_lectura
class MapeadorTicket(Mapeador[Ticket], RepositorioTicket):
    """Respalda los tickets registrados o atendidos ante una caída de la BD (RT04)."""

    _RAIZ = "Ticket"

    def __init__(self, gestor: GestorContingencia):
        super().__init__("ticket", gestor)

    # --- Mapeador<Ticket> -----------------------------------------------------------------------
    def insertar(self, objeto: Ticket) -> int:
        datos = self._a_datos(objeto, "insertar")

        def accion() -> int:
            self._escribir_insertar(datos)
            return datos["id"]

        id = self._escribir("insertar", objeto, accion)
        objeto.id = id
        self._asignar_ids_de_movimientos(objeto, datos)
        return id

    def actualizar(self, objeto: Ticket) -> bool:
        datos = self._a_datos(objeto, "actualizar")
        try:
            self._escribir("actualizar", objeto, lambda: self._escribir_actualizar(datos))
        except NoEncontradoError:
            return False
        self._asignar_ids_de_movimientos(objeto, datos)
        return True

    def _a_contenido(self, operacion: str, objeto: Ticket) -> str:
        return a_json(self._a_datos(objeto, operacion))

    def buscar_por_id(self, id: int) -> Ticket:
        encontrados = self._cargar(TicketOrm.objects.filter(id=id))
        if not encontrados:
            raise NoEncontradoError(f"No existe el ticket {id}")
        return encontrados[0]

    def buscar_por_filtro(self, filtro: str) -> list[Ticket]:
        consulta = TicketOrm.objects.all()
        texto = (filtro or "").strip()
        if texto:
            consulta = consulta.filter(
                Q(descripcion__icontains=texto)
                | Q(categoria__icontains=texto)
                | Q(estado__icontains=texto)
                | Q(reportante__nombre__icontains=texto)
            )
        return self._cargar(consulta)

    # --- RepositorioTicket ----------------------------------------------------------------------
    def buscar_creados_el(self, fecha: date) -> list[Ticket]:
        inicio, fin = rango_del_dia(fecha)
        return self._cargar(TicketOrm.objects.filter(fecha_creacion__gte=inicio, fecha_creacion__lt=fin))

    def buscar_abiertos(self) -> list[Ticket]:
        return self._cargar(TicketOrm.objects.exclude(estado=EstadoTicket.RESUELTO.value))

    def buscar_por_reportante(self, id_usuario: int) -> list[Ticket]:
        return self._cargar(TicketOrm.objects.filter(reportante_id=id_usuario))

    @traducir_restauracion
    def restaurar(self, contenido: str) -> None:
        """Reaplica el evento respaldado (insertar o actualizar); no vuelve a respaldar."""
        datos = de_json(contenido)
        escribir = self._escribir_insertar if datos["_operacion"] == "insertar" else self._escribir_actualizar
        with transaction.atomic():
            escribir(datos)

    # --- dominio -> datos / datos -> filas ------------------------------------------------------
    @staticmethod
    def _a_datos(t: Ticket, operacion: str) -> dict[str, Any]:
        if t.reportante.id is None or t.nivel_actual.id is None:
            raise ValidacionError("ticket", "El reportante y el nivel deben estar guardados")
        if t.sitio_afectado is not None and t.sitio_afectado.id is None:
            raise ValidacionError("sitio", "El sitio afectado debe estar guardado")
        nuevos = [m for m in t.movimientos if m.id is None]
        if any(m.responsable.id is None or m.nivel_resultante.id is None for m in nuevos):
            raise ValidacionError("movimientos", "El responsable y el nivel de cada movimiento deben estar guardados")
        return {
            "_operacion": operacion,
            "id": t.id if operacion != "insertar" else None,
            "id_reportante": t.reportante.id,
            "id_sitio_afectado": t.sitio_afectado.id if t.sitio_afectado is not None else None,
            "id_nivel_actual": t.nivel_actual.id,
            "descripcion": t.descripcion,
            "fecha_creacion": iso(t.fecha_creacion),
            "categoria": t.categoria.value,
            "estado": t.estado.value,
            # Los movimientos son solo de alta: viajan los que aún no tienen id.
            "movimientos": [
                {
                    "id": None,
                    "id_responsable": m.responsable.id,
                    "id_nivel_resultante": m.nivel_resultante.id,
                    "fecha": iso(m.fecha),
                    "observacion": m.observacion,
                    "estado_resultante": m.estado_resultante.value,
                }
                for m in nuevos
            ],
        }

    @staticmethod
    def _asignar_ids_de_movimientos(t: Ticket, datos: dict[str, Any]) -> None:
        nuevos = [m for m in t.movimientos if m.id is None]
        for movimiento, d in zip(nuevos, datos["movimientos"], strict=True):
            movimiento.id = d["id"]

    def _escribir_insertar(self, d: dict[str, Any]) -> None:
        fila = TicketOrm(
            reportante_id=d["id_reportante"],
            sitio_afectado_id=d["id_sitio_afectado"],
            nivel_actual_id=d["id_nivel_actual"],
            descripcion=d["descripcion"],
            fecha_creacion=a_fecha_hora(d["fecha_creacion"]),
            categoria=d["categoria"],
            estado=d["estado"],
        )
        fila.save(force_insert=True)
        d["id"] = fila.id
        self._insertar_movimientos(d)

    def _escribir_actualizar(self, d: dict[str, Any]) -> None:
        actualizado(
            TicketOrm.objects.filter(id=d["id"]).update(
                nivel_actual_id=d["id_nivel_actual"],
                estado=d["estado"],
                descripcion=d["descripcion"],
                categoria=d["categoria"],
            ),
            "el ticket",
            d["id"],
        )
        self._insertar_movimientos(d)

    @staticmethod
    def _insertar_movimientos(d: dict[str, Any]) -> None:
        for m in d["movimientos"]:
            fila = MovimientoTicketOrm(
                ticket_id=d["id"],
                responsable_id=m["id_responsable"],
                nivel_resultante_id=m["id_nivel_resultante"],
                fecha=a_fecha_hora(m["fecha"]),
                observacion=m["observacion"],
                estado_resultante=m["estado_resultante"],
            )
            fila.save(force_insert=True)
            m["id"] = fila.id

    @staticmethod
    def _cargar(consulta) -> list[Ticket]:
        filas = list(consulta.select_related("nivel_actual", "sitio_afectado").order_by("id"))
        movimientos = list(
            MovimientoTicketOrm.objects.filter(ticket_id__in=[f.id for f in filas])
            .select_related("nivel_resultante")
            .order_by("id")
        )
        cargador = Cargador()
        usuarios = {u.id: u for u in cargador.usuarios(sorted({f.reportante_id for f in filas}))}
        empleados = cargador.empleados([m.responsable_id for m in movimientos])
        por_ticket: dict[int, list[MovimientoTicket]] = {}
        for m in movimientos:
            por_ticket.setdefault(m.ticket_id, []).append(
                MovimientoTicket(
                    m.observacion or "",
                    EstadoTicket(m.estado_resultante),
                    cargador.nivel(m.nivel_resultante),
                    empleados[m.responsable_id],
                    id=m.id,
                    fecha=m.fecha,
                )
            )
        return [
            Ticket(
                f.descripcion,
                CategoriaTicket(f.categoria),
                usuarios[f.reportante_id],
                cargador.nivel(f.nivel_actual),
                id=f.id,
                fecha_creacion=f.fecha_creacion,
                estado=EstadoTicket(f.estado),
                sitio_afectado=cargador.sitio(f.sitio_afectado) if f.sitio_afectado_id else None,
                movimientos=por_ticket.get(f.id, []),
            )
            for f in filas
        ]
