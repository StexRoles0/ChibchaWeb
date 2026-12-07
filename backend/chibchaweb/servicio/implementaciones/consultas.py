"""Consultas (CON): listado y detalle parametrizados por el tipo de entidad (texto)."""

from __future__ import annotations

from collections.abc import Callable

from chibchaweb.dominio.cuentas import Cliente, Distribuidor, Empleado, TarjetaCredito
from chibchaweb.dominio.errores import ContingenciaActivaError, NoEncontradoError
from chibchaweb.dominio.hospedaje import EstadoSuscripcion
from chibchaweb.dominio.repositorios import RepositorioTicket, RepositorioUsuario
from chibchaweb.servicio.dto import ResultadoConsulta
from chibchaweb.servicio.implementaciones._comun import a_campos, a_fila, fecha_hora
from chibchaweb.servicio.interfaces import ServicioConsultas

_NO_PUDO = "La consulta no pudo realizarse; intente de nuevo más tarde"


class ServicioConsultasImpl(ServicioConsultas):
    def __init__(self, usuarios: RepositorioUsuario, tickets: RepositorioTicket):
        self._usuarios = usuarios
        self._tickets = tickets

    def consultar_listado(self, tipo_entidad: str) -> ResultadoConsulta:
        """CU-CON-01. El filtro por texto lo hace el frontend (D-17)."""
        tipo = (tipo_entidad or "").strip().upper()
        listados: dict[str, Callable[[], list[str]]] = {
            "CLIENTE": lambda: [a_fila(c.id, c.nombre, c.correo, c.activo) for c in self._usuarios.buscar_clientes("")],
            "EMPLEADO": lambda: [
                a_fila(e.id, e.nombre, e.documento, e.rol.nombre, e.activo) for e in self._usuarios.buscar_empleados("")
            ],
            "DISTRIBUIDOR": lambda: [
                a_fila(d.id, d.nombre, d.codigo, d.categoria.nombre(), d.cantidad_referidos(), d.activo)
                for d in self._usuarios.buscar_distribuidores("")
            ],
        }
        if tipo not in listados:
            return ResultadoConsulta(False, f"No hay listado para el tipo de entidad {tipo_entidad!r}")
        try:
            return ResultadoConsulta(True, None, tuple(listados[tipo]()))
        except ContingenciaActivaError:
            return ResultadoConsulta(False, _NO_PUDO)

    def consultar_detalle(self, tipo_entidad: str, id_seleccionado: int) -> ResultadoConsulta:
        """CU-CON-02. Un id que no existe es ``NoEncontradoError`` (404)."""
        tipo = (tipo_entidad or "").strip().upper()
        armar = {
            "CLIENTE": self._cliente,
            "EMPLEADO": self._empleado,
            "DISTRIBUIDOR": self._distribuidor,
            "TICKET": self._ticket,
        }.get(tipo)
        if armar is None:
            return ResultadoConsulta(False, f"Tipo de entidad desconocido: {tipo_entidad!r}")
        try:
            return ResultadoConsulta(True, None, (), armar(id_seleccionado))
        except ContingenciaActivaError:
            return ResultadoConsulta(False, _NO_PUDO)

    # --- detalles -----------------------------------------------------------------------------
    def _cliente(self, id: int) -> tuple[str, ...]:
        c = self._usuarios.buscar_por_id(id)
        if not isinstance(c, Cliente):
            raise NoEncontradoError(f"No existe el cliente {id}")
        s = next(
            (s for s in c.suscripciones if s.estado in (EstadoSuscripcion.ACTIVA, EstadoSuscripcion.EN_MORA)), None
        )
        s = s or next(iter(c.suscripciones), None)
        tarjeta = c.medio_pago
        return a_campos(
            [
                ("nombre", c.nombre),
                ("correo", c.correo),
                ("telefono", c.telefono),
                ("residencia", f"{c.residencia.linea}, {c.residencia.ciudad} {c.residencia.codigo_postal}"),
                ("facturacion", f"{c.facturacion.linea}, {c.facturacion.ciudad} {c.facturacion.codigo_postal}"),
                ("tarjeta", tarjeta.descripcion() if isinstance(tarjeta, TarjetaCredito) else ""),
                ("sitio", s.sitio.subdominio if s else None),
                ("plataforma", s.sitio.plataforma.value if s else None),
                ("paquete", s.paquete.nombre if s else None),
                ("plan", s.plan.nombre if s else None),
                ("estadoSuscripcion", s.estado.value if s else None),
                ("fechaCorte", s.fecha_corte.isoformat() if s else None),
                ("distribuidor", c.distribuidor.codigo if c.distribuidor else None),
                ("activo", c.activo),
            ]
        )

    def _empleado(self, id: int) -> tuple[str, ...]:
        e = self._usuarios.buscar_por_id(id)
        if not isinstance(e, Empleado):
            raise NoEncontradoError(f"No existe el empleado {id}")
        return a_campos(
            [
                ("nombre", e.nombre),
                ("documento", e.documento),
                ("correo", e.correo),
                ("telefono", e.telefono),
                ("idCargo", e.rol.id),
                ("cargo", e.rol.nombre),
                ("activo", e.activo),
                ("fechaRegistro", fecha_hora(e.fecha_registro)),
            ]
        )

    def _distribuidor(self, id: int) -> tuple[str, ...]:
        d = self._usuarios.buscar_por_id(id)
        if not isinstance(d, Distribuidor):
            raise NoEncontradoError(f"No existe el distribuidor {id}")
        return a_campos(
            [
                ("nombre", d.nombre),
                ("documento", d.documento),
                ("correo", d.correo),
                ("telefono", d.telefono),
                ("codigo", d.codigo),
                ("categoria", d.categoria.nombre()),
                ("referidos", d.cantidad_referidos()),
                ("fechaProximaLiquidacion", d.fecha_proxima_liquidacion.isoformat()),
                ("activo", d.activo),
            ]
        )

    def _ticket(self, id: int) -> tuple[str, ...]:
        t = self._tickets.buscar_por_id(id)
        pares: list[tuple[str, object]] = [
            ("categoria", t.categoria.value),
            ("estado", t.estado.value),
            ("nivel", t.nivel_actual.nombre),
            ("reportante", t.reportante.nombre),
            ("fechaCreacion", fecha_hora(t.fecha_creacion)),
            ("descripcion", t.descripcion),
        ]
        for m in t.historial():
            pares.append(
                (
                    "movimiento",
                    f"{m.fecha.astimezone(t.fecha_creacion.tzinfo):%Y-%m-%d %H:%M}|{m.responsable.nombre}|"
                    f"{m.estado_resultante.value}|{m.nivel_resultante.nombre}|{m.observacion}",
                )
            )
        return a_campos(pares)
