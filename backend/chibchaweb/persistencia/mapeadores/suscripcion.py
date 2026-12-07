"""MapeadorSuscripcion: agregado Suscripcion con su sitio web y sus pagos."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

from django.db import transaction
from django.db.models import Q

from chibchaweb.dominio.errores import NoEncontradoError, ValidacionError
from chibchaweb.dominio.facturacion import Pago
from chibchaweb.dominio.hospedaje import EstadoSuscripcion, SitioWeb, Suscripcion
from chibchaweb.dominio.repositorios import RepositorioSuscripcion
from chibchaweb.dominio.respaldo import GestorContingencia
from chibchaweb.persistencia.mapeadores._cargador import RELACIONES_CLIENTE, Cargador
from chibchaweb.persistencia.mapeadores.base import (
    Mapeador,
    a_decimal,
    a_fecha,
    a_fecha_hora,
    a_json,
    actualizado,
    de_json,
    iso,
    traducir_fallas_de_lectura,
    traducir_restauracion,
    traducir_unico,
)
from chibchaweb.persistencia.mapeadores.usuario import MapeadorUsuario
from chibchaweb.persistencia.modelos_orm import ClienteOrm, PagoOrm, SitioWebOrm, SuscripcionOrm


@traducir_fallas_de_lectura
class MapeadorSuscripcion(Mapeador[Suscripcion], RepositorioSuscripcion):
    """Respalda los cobros ejecutados ante una caída de la BD (RT04)."""

    _RAIZ = "Suscripcion"

    def __init__(self, gestor: GestorContingencia):
        super().__init__("suscripcion", gestor)

    def _escribir[R](self, operacion: str, objeto: Suscripcion, accion: Callable[[], R]) -> R:
        """Las suscripciones forman parte del agregado ``Cliente``: al escribirlas se descarta su copia en memoria."""
        try:
            return super()._escribir(operacion, objeto, accion)
        finally:
            MapeadorUsuario.olvidar_usuario(objeto.titular.id)

    # --- Mapeador<Suscripcion> ------------------------------------------------------------------
    def insertar(self, objeto: Suscripcion) -> int:
        datos = self._a_datos(objeto, "insertar")

        def accion() -> int:
            traducir_unico(lambda: self._escribir_insertar(datos))
            return datos["id"]

        id = self._escribir("insertar", objeto, accion)
        objeto.id = id
        if objeto.sitio.id is None:
            objeto.sitio.id = datos["sitio"]["id"]
        self._asignar_ids_de_pagos(objeto, datos)
        return id

    def actualizar(self, objeto: Suscripcion) -> bool:
        """Actualiza la suscripción (estado, corte, paquete, plan), su sitio y escribe los pagos nuevos."""
        datos = self._a_datos(objeto, "actualizar")
        try:
            self._escribir("actualizar", objeto, lambda: traducir_unico(lambda: self._escribir_actualizar(datos)))
        except NoEncontradoError:
            return False
        self._asignar_ids_de_pagos(objeto, datos)
        return True

    def _a_contenido(self, operacion: str, objeto: Suscripcion) -> str:
        return a_json(self._a_datos(objeto, operacion))

    def buscar_por_id(self, id: int) -> Suscripcion:
        encontradas = self._cargar(SuscripcionOrm.objects.filter(id=id))
        if not encontradas:
            raise NoEncontradoError(f"No existe la suscripción {id}")
        return encontradas[0]

    def buscar_por_filtro(self, filtro: str) -> list[Suscripcion]:
        consulta = SuscripcionOrm.objects.all()
        texto = (filtro or "").strip()
        if texto:
            consulta = consulta.filter(
                Q(sitio__subdominio__icontains=texto)
                | Q(titular__usuario__nombre__icontains=texto)
                | Q(titular__usuario__correo__icontains=texto)
            )
        return self._cargar(consulta)

    # --- RepositorioSuscripcion -----------------------------------------------------------------
    def buscar_por_cobrar(self, fecha: date) -> list[Suscripcion]:
        """ACTIVA con corte cumplido, o EN_MORA con el reintento programado para la fecha (RN-17)."""
        return self._cargar(
            SuscripcionOrm.objects.filter(
                Q(estado=EstadoSuscripcion.ACTIVA.value, fecha_corte__lte=fecha)
                | Q(estado=EstadoSuscripcion.EN_MORA.value, fecha_proximo_intento__lte=fecha)
            )
        )

    def buscar_sitio(self, id: int) -> SitioWeb:
        fila = SitioWebOrm.objects.filter(id=id).first()
        if fila is None:
            raise NoEncontradoError(f"No existe el sitio {id}")
        return Cargador().sitio(fila)

    @traducir_restauracion
    def restaurar(self, contenido: str) -> None:
        """Reaplica el evento respaldado (insertar o actualizar); no vuelve a respaldar."""
        datos = de_json(contenido)
        escribir = self._escribir_insertar if datos["_operacion"] == "insertar" else self._escribir_actualizar
        with transaction.atomic():
            traducir_unico(lambda: escribir(datos))
        MapeadorUsuario.olvidar_usuario(datos["id_titular"] if "id_titular" in datos else None)

    # --- consultas ------------------------------------------------------------------------------
    @staticmethod
    def _cargar(consulta) -> list[Suscripcion]:
        filas = list(consulta.order_by("id").values_list("id", "titular_id"))
        cargador = Cargador()
        titulares = {titular for _, titular in filas}
        if titulares:  # los titulares se cargan con todas sus suscripciones y pagos (quedan en el mapa del cargador)
            cargador.clientes(ClienteOrm.objects.filter(usuario_id__in=titulares).select_related(*RELACIONES_CLIENTE))
        return [s for id, _ in filas if (s := cargador.suscripcion(id)) is not None]

    # --- dominio -> datos -----------------------------------------------------------------------
    def _a_datos(self, s: Suscripcion, operacion: str) -> dict[str, Any]:
        con_ids = operacion != "insertar"
        if s.titular.id is None or s.paquete.id is None or s.plan.id is None:
            raise ValidacionError("suscripcion", "El titular, el paquete y el plan deben estar guardados")
        sitio = s.sitio
        return {
            "_operacion": operacion,
            "id": s.id if con_ids else None,
            "id_titular": s.titular.id,
            "sitio": {
                "id": sitio.id if con_ids else None,
                "subdominio": sitio.subdominio,
                "plataforma": sitio.plataforma.value,
            },
            "id_paquete": s.paquete.id,
            "id_plan": s.plan.id,
            "fecha_inicio": iso(s.fecha_inicio),
            "fecha_corte": iso(s.fecha_corte),
            "estado": s.estado.value,
            "intentos_fallidos": s.intentos_fallidos,
            "fecha_proximo_intento": iso(s.fecha_proximo_intento),
            # Solo los pagos que aún no están en la BD: así reaplicar el evento no duplica los anteriores.
            "pagos": [self._pago_a_datos(p) for p in s.pagos if p.id is None],
        }

    @staticmethod
    def _pago_a_datos(p: Pago) -> dict[str, Any]:
        return {
            "id": None,
            "id_suscripcion": p.suscripcion.id,
            "monto": str(p.monto),
            "fecha": iso(p.fecha),
            "estado": p.estado.value,
            "referencia_franquicia": p.referencia_franquicia,
            "comisionado": p.comisionado,
        }

    @staticmethod
    def _asignar_ids_de_pagos(s: Suscripcion, datos: dict[str, Any]) -> None:
        """Copia al dominio los ids de los pagos que se acaban de insertar (los que no tenían)."""
        nuevos = [p for p in s.pagos if p.id is None]
        for pago, d in zip(nuevos, datos["pagos"], strict=True):
            pago.id = d["id"]

    # --- datos -> filas -------------------------------------------------------------------------
    def _escribir_insertar(self, d: dict[str, Any]) -> None:
        sitio = d["sitio"]
        fila_sitio = SitioWebOrm(subdominio=sitio["subdominio"], plataforma=sitio["plataforma"])
        fila_sitio.save(force_insert=True)
        sitio["id"] = fila_sitio.id
        fila = SuscripcionOrm(
            titular_id=d["id_titular"],
            sitio_id=fila_sitio.id,
            paquete_id=d["id_paquete"],
            plan_id=d["id_plan"],
            fecha_inicio=a_fecha(d["fecha_inicio"]),
            fecha_corte=a_fecha(d["fecha_corte"]),
            estado=d["estado"],
            intentos_fallidos=d["intentos_fallidos"],
            fecha_proximo_intento=a_fecha(d["fecha_proximo_intento"]),
        )
        fila.save(force_insert=True)
        d["id"] = fila.id
        for pago in d["pagos"]:
            pago["id_suscripcion"] = fila.id
            self._insertar_pago(pago)

    def _escribir_actualizar(self, d: dict[str, Any]) -> None:
        sitio = d["sitio"]
        actualizado(
            SuscripcionOrm.objects.filter(id=d["id"]).update(
                paquete_id=d["id_paquete"],
                plan_id=d["id_plan"],
                fecha_corte=a_fecha(d["fecha_corte"]),
                estado=d["estado"],
                intentos_fallidos=d["intentos_fallidos"],
                fecha_proximo_intento=a_fecha(d["fecha_proximo_intento"]),
            ),
            "la suscripción",
            d["id"],
        )
        SitioWebOrm.objects.filter(suscripcion__id=d["id"]).update(
            subdominio=sitio["subdominio"], plataforma=sitio["plataforma"]
        )
        for pago in d["pagos"]:
            self._insertar_pago(pago)

    @staticmethod
    def _insertar_pago(p: dict[str, Any]) -> None:
        fila = PagoOrm(
            suscripcion_id=p["id_suscripcion"],
            monto=a_decimal(p["monto"]),
            fecha=a_fecha_hora(p["fecha"]),
            estado=p["estado"],
            referencia_franquicia=p["referencia_franquicia"],
            comisionado=p["comisionado"],
        )
        fila.save(force_insert=True)
        p["id"] = fila.id
