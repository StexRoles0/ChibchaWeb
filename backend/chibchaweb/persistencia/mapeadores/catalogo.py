"""MapeadorCatalogo: catálogos de solo lectura (paquetes, planes, franquicias, roles y niveles de servicio)."""

from __future__ import annotations

import threading
from dataclasses import dataclass

from chibchaweb.dominio.cuentas import Franquicia, Rol
from chibchaweb.dominio.errores import NoEncontradoError
from chibchaweb.dominio.hospedaje import PaqueteHosting, PlanPago
from chibchaweb.dominio.repositorios import RepositorioCatalogo
from chibchaweb.dominio.soporte import NivelServicio
from chibchaweb.persistencia.mapeadores._cargador import Cargador
from chibchaweb.persistencia.mapeadores.base import traducir_fallas_de_lectura
from chibchaweb.persistencia.modelos_orm import (
    FranquiciaOrm,
    NivelServicioOrm,
    PaqueteHostingOrm,
    PlanPagoOrm,
    RolOrm,
)


@traducir_fallas_de_lectura
class MapeadorCatalogo(RepositorioCatalogo):
    """Solo lectura; no hereda de ``Mapeador<T>`` (el modelo no lo indica).

    Carga perezosa, una sola vez, de todo el catálogo (D-27): después de la primera lectura exitosa no vuelve a
    consultar la BD. Si nunca se cargó y la BD está caída, el error es el de siempre (503).
    """

    def __init__(self):
        self._cerrojo = threading.Lock()
        self._datos: _Catalogo | None = None

    def _catalogo(self) -> _Catalogo:
        with self._cerrojo:
            if self._datos is None:
                cargador = Cargador()
                self._datos = _Catalogo(
                    paquetes=[cargador.paquete(f) for f in PaqueteHostingOrm.objects.order_by("id")],
                    planes=[cargador.plan(f) for f in PlanPagoOrm.objects.order_by("id")],
                    franquicias=[cargador.franquicia(f) for f in FranquiciaOrm.objects.order_by("id")],
                    roles=[
                        cargador.rol_de_fila(f) for f in RolOrm.objects.prefetch_related("operaciones").order_by("id")
                    ],
                    niveles=[cargador.nivel(f) for f in NivelServicioOrm.objects.order_by("orden")],
                )
            return self._datos

    def listar_paquetes(self) -> list[PaqueteHosting]:
        return list(self._catalogo().paquetes)

    def buscar_paquete(self, id: int) -> PaqueteHosting:
        encontrado = next((p for p in self._catalogo().paquetes if p.id == id), None)
        if encontrado is None:
            raise NoEncontradoError(f"No existe el paquete {id}")
        return encontrado

    def listar_planes(self) -> list[PlanPago]:
        return list(self._catalogo().planes)

    def buscar_plan(self, id: int) -> PlanPago:
        encontrado = next((p for p in self._catalogo().planes if p.id == id), None)
        if encontrado is None:
            raise NoEncontradoError(f"No existe el plan {id}")
        return encontrado

    def buscar_franquicia(self, nombre: str) -> Franquicia:
        buscado = (nombre or "").strip().upper()
        encontrada = next((f for f in self._catalogo().franquicias if f.nombre == buscado), None)
        if encontrada is None:
            raise NoEncontradoError(f"No existe la franquicia {nombre}")
        return encontrada

    def buscar_rol(self, id: int) -> Rol:
        encontrado = next((r for r in self._catalogo().roles if r.id == id), None)
        if encontrado is None:
            raise NoEncontradoError(f"No existe el rol {id}")
        return encontrado

    def buscar_nivel_inicial(self) -> NivelServicio:
        encontrado = next((n for n in self._catalogo().niveles if n.orden == 1), None)
        if encontrado is None:
            raise NoEncontradoError("No existe el nivel de servicio de orden 1")
        return encontrado

    def buscar_nivel_siguiente(self, actual: NivelServicio) -> NivelServicio | None:
        return next((n for n in self._catalogo().niveles if n.orden > actual.orden), None)

    def listar_roles(self) -> list[Rol]:
        return list(self._catalogo().roles)


@dataclass
class _Catalogo:
    paquetes: list[PaqueteHosting]
    planes: list[PlanPago]
    franquicias: list[Franquicia]
    roles: list[Rol]
    niveles: list[NivelServicio]
