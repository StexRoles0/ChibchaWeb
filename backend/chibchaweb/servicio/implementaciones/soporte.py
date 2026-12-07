"""Soporte (SOP): registro, bandeja diaria y enrutamiento de tickets."""

from __future__ import annotations

from datetime import date

from chibchaweb.dominio.cuentas import Empleado
from chibchaweb.dominio.errores import ContingenciaActivaError, ErrorDominio, NoEncontradoError
from chibchaweb.dominio.repositorios import RepositorioCatalogo, RepositorioTicket, RepositorioUsuario
from chibchaweb.dominio.soporte import CategoriaTicket, EstadoTicket, Ticket
from chibchaweb.servicio._tiempo import ZONA
from chibchaweb.servicio.dto import DatosTicket, ResultadoConsulta, ResultadoOperacion, ResultadoValidacion
from chibchaweb.servicio.implementaciones._comun import (
    a_fila,
    en_contingencia,
    exito,
    fallo,
    fecha_hora,
    validacion,
)
from chibchaweb.servicio.interfaces import ServicioSoporte


class ServicioSoporteImpl(ServicioSoporte):
    def __init__(self, tickets: RepositorioTicket, usuarios: RepositorioUsuario, catalogo: RepositorioCatalogo):
        self._tickets = tickets
        self._usuarios = usuarios
        self._catalogo = catalogo

    def validar_ticket(self, datos_ticket: DatosTicket) -> ResultadoValidacion:
        errores = []
        if (datos_ticket.categoria or "").strip().upper() not in {c.value for c in CategoriaTicket}:
            errores.append("categoria: Elija RENDIMIENTO, CORREO, BASE_DATOS, DOMINIO u OTRA")
        if not (datos_ticket.descripcion or "").strip():
            errores.append("descripcion: La descripción es obligatoria")
        return validacion(errores)

    def registrar_ticket(self, datos_ticket: DatosTicket) -> ResultadoOperacion:
        """CU-SOP-01 (RN-29). Empieza ``ABIERTO`` en el nivel inicial; ``sitio_afectado`` queda nulo (D-20)."""
        errores = self.validar_ticket(datos_ticket).errores
        if errores:
            return fallo(errores[0])
        usuario = self._usuarios.buscar_por_id(datos_ticket.id_usuario)
        try:
            ticket = Ticket(
                datos_ticket.descripcion,
                CategoriaTicket(datos_ticket.categoria.strip().upper()),
                usuario,
                self._catalogo.buscar_nivel_inicial(),
            )
        except ErrorDominio as error:
            return fallo(error.mensaje)
        try:
            return exito("Ticket registrado", self._tickets.insertar(ticket))
        except ContingenciaActivaError:
            return en_contingencia()

    def consultar_tickets_diario(self, fecha: date) -> ResultadoConsulta:
        """CU-SOP-02 (RN-31). Creados ese día y abiertos, sin repetir, del más reciente al más antiguo."""
        try:
            por_id: dict[int | None, Ticket] = {}
            for t in [*self._tickets.buscar_creados_el(fecha), *self._tickets.buscar_abiertos()]:
                por_id.setdefault(t.id, t)
        except ContingenciaActivaError:
            return ResultadoConsulta(False, "Los tickets no pudieron obtenerse; intente de nuevo más tarde")
        ordenados = sorted(por_id.values(), key=lambda t: (t.fecha_creacion, t.id or 0), reverse=True)
        filas = (
            a_fila(t.id, t.categoria.value, t.nivel_actual.nombre, t.estado.value, fecha_hora(t.fecha_creacion))
            for t in ordenados
            if t.fecha_creacion.astimezone(ZONA).date() == fecha or t.esta_abierto()
        )
        return ResultadoConsulta(True, None, tuple(filas))

    def marcar_resuelto(self, id_ticket: int, id_empleado: int, observacion: str) -> ResultadoOperacion:
        """CU-SOP-03 (RN-30)."""
        ticket, empleado = self._cargar(id_ticket, id_empleado)
        if not ticket.resolver(empleado, observacion):
            return fallo(self._motivo(ticket, observacion))
        return self._guardar(ticket, "Ticket marcado como resuelto")

    def escalar_ticket(self, id_ticket: int, id_empleado: int, observacion: str) -> ResultadoOperacion:
        """CU-SOP-03 (RN-30). En el último nivel no hay siguiente y el dominio devuelve ``False``."""
        ticket, empleado = self._cargar(id_ticket, id_empleado)
        siguiente = self._catalogo.buscar_nivel_siguiente(ticket.nivel_actual)
        if not ticket.escalar(siguiente, empleado, observacion):  # type: ignore[arg-type]
            return fallo(self._motivo(ticket, observacion))
        return self._guardar(ticket, f"Ticket escalado al nivel {ticket.nivel_actual.nombre}")

    # --- auxiliares ---------------------------------------------------------------------------
    def _cargar(self, id_ticket: int, id_empleado: int) -> tuple[Ticket, Empleado]:
        ticket = self._tickets.buscar_por_id(id_ticket)
        empleado = self._usuarios.buscar_por_id(id_empleado)
        if not isinstance(empleado, Empleado):
            raise NoEncontradoError(f"No existe el empleado {id_empleado}")
        return ticket, empleado

    @staticmethod
    def _motivo(ticket: Ticket, observacion: str) -> str:
        if ticket.estado is EstadoTicket.RESUELTO:
            return "El ticket ya está resuelto"
        if not (observacion or "").strip():
            return "La observación es obligatoria"
        if ticket.nivel_actual.es_ultimo:
            return "El ticket ya está en el último nivel de servicio"
        return "El ticket no puede enrutarse con esos datos"

    def _guardar(self, ticket: Ticket, mensaje: str) -> ResultadoOperacion:
        try:
            self._tickets.actualizar(ticket)
        except ContingenciaActivaError:
            return en_contingencia()
        return exito(mensaje, ticket.id)
