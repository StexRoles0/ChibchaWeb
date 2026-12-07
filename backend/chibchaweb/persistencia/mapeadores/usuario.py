"""MapeadorUsuario: agregado Usuario (cliente, empleado, distribuidor) con direcciones, tarjeta y cuenta."""

from __future__ import annotations

import copy
import threading
import time
import weakref
from datetime import date
from typing import Any

from django.db import transaction
from django.db.models import Q

from chibchaweb.dominio.cuentas import Cliente, Distribuidor, Empleado, TarjetaCredito, Usuario
from chibchaweb.dominio.errores import ContingenciaActivaError, NoEncontradoError, ValidacionError
from chibchaweb.dominio.repositorios import RepositorioUsuario
from chibchaweb.dominio.respaldo import GestorContingencia
from chibchaweb.persistencia.mapeadores._cargador import (
    RELACIONES_CLIENTE,
    Cargador,
    categoria_a_columna,
    cifrar_numero,
)
from chibchaweb.persistencia.mapeadores.base import (
    Mapeador,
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
from chibchaweb.persistencia.modelos_orm import (
    ClienteOrm,
    CuentaAccesoOrm,
    DireccionOrm,
    DistribuidorOrm,
    EmpleadoOrm,
    MedioPagoOrm,
    SitioWebOrm,
    SuscripcionOrm,
    TarjetaCreditoOrm,
    UsuarioOrm,
)

_VIGENCIA_MAPA_S = 10 * 60
_TIPOS = ((Cliente, "CLIENTE"), (Empleado, "EMPLEADO"), (Distribuidor, "DISTRIBUIDOR"))


@traducir_fallas_de_lectura
class MapeadorUsuario(Mapeador[Usuario], RepositorioUsuario):
    """Respalda los datos sensibles del cliente ante una caída de la BD (RT04)."""

    _RAIZ = "Usuario"

    def __init__(self, gestor: GestorContingencia):
        super().__init__("usuario", gestor)
        # Identity Map privado (D-27): usuarios por id con su vencimiento. Se guardan y se entregan copias para que
        # un cambio que no llegó a escribirse no ensucie el mapa. Vence a los 10 minutos (otro proceso, como el
        # cobro programado, puede cambiar la BD) y se descarta si cambian las suscripciones del cliente.
        self._mapa: dict[int, tuple[Usuario, float]] = {}
        self._cerrojo_mapa = threading.Lock()
        MapeadorUsuario._instancias.add(self)

    _instancias: weakref.WeakSet[MapeadorUsuario] = weakref.WeakSet()

    @staticmethod
    def olvidar_usuario(id_usuario: int | None) -> None:
        """Descarta al usuario del mapa de todos los mapeadores (lo usa ``MapeadorSuscripcion`` al escribir)."""
        for mapeador in list(MapeadorUsuario._instancias):
            with mapeador._cerrojo_mapa:
                mapeador._mapa.pop(id_usuario, None)  # type: ignore[arg-type]

    def _recordar(self, usuario: Usuario | None) -> Usuario | None:
        if usuario is not None and usuario.id is not None:
            copia = copy.deepcopy(usuario)
            if isinstance(copia, Cliente) and isinstance(copia.medio_pago, TarjetaCredito):
                copia.medio_pago._codigo_seguridad = None  # nunca se conserva (RN-10)
            with self._cerrojo_mapa:
                self._mapa[usuario.id] = (copia, time.monotonic() + _VIGENCIA_MAPA_S)
        return usuario

    def _recordado(self, id: int) -> Usuario | None:
        with self._cerrojo_mapa:
            entrada = self._mapa.get(id)
            if entrada is not None and entrada[1] <= time.monotonic():
                del self._mapa[id]
                entrada = None
        return copy.deepcopy(entrada[0]) if entrada is not None else None

    # --- Mapeador<Usuario> ----------------------------------------------------------------------
    def insertar(self, objeto: Usuario) -> int:
        datos = self._a_datos(objeto, "insertar")
        # Las suscripciones solo viajan en el respaldo: en el flujo normal las guarda MapeadorSuscripcion.
        datos.pop("suscripciones", None)

        def accion() -> int:
            traducir_unico(lambda: self._escribir_insertar(datos))
            return datos["id"]

        try:
            id = self._escribir("insertar", objeto, accion)
        except ContingenciaActivaError:
            self._recordar(objeto)  # la escritura quedó respaldada: el mapa ya refleja el cambio (si tiene id)
            raise
        self._asignar_ids(objeto, datos)
        self._recordar(objeto)
        return id

    def actualizar(self, objeto: Usuario) -> bool:
        datos = self._a_datos(objeto, "actualizar")
        try:
            self._escribir("actualizar", objeto, lambda: traducir_unico(lambda: self._escribir_actualizar(datos)))
        except NoEncontradoError:
            return False
        except ContingenciaActivaError:
            self._recordar(objeto)  # la escritura quedó respaldada: el mapa ya refleja el cambio
            raise
        self._asignar_ids(objeto, datos)
        self._recordar(objeto)
        return True

    def _a_contenido(self, operacion: str, objeto: Usuario) -> str:
        return a_json(self._a_datos(objeto, operacion))

    def buscar_por_id(self, id: int) -> Usuario:
        recordado = self._recordado(id)
        if recordado is not None:
            return recordado
        usuarios = self._cargador().usuarios([id])
        if not usuarios:
            raise NoEncontradoError(f"No existe el usuario {id}")
        self._recordar(usuarios[0])
        return usuarios[0]

    def buscar_por_filtro(self, filtro: str) -> list[Usuario]:
        return self._cargar(self._filtrar(UsuarioOrm.objects.all(), filtro))

    # --- RepositorioUsuario ---------------------------------------------------------------------
    def buscar_por_identificador_externo(self, identificador: str) -> Usuario | None:
        cuenta = CuentaAccesoOrm.objects.filter(identificador_externo=(identificador or "").strip()).first()
        # Inicio de sesión: el usuario queda en el mapa (D-27).
        return self._recordar(self._uno(cuenta.titular_id)) if cuenta else None

    def buscar_distribuidor_por_codigo(self, codigo: str) -> Distribuidor | None:
        fila = (
            DistribuidorOrm.objects.filter(codigo=(codigo or "").strip(), usuario__activo=True)
            .select_related("usuario")
            .first()
        )
        if fila is None:
            return None
        return self._cargador().distribuidores([fila])[0]

    def buscar_por_correo(self, correo: str) -> Usuario | None:
        fila = UsuarioOrm.objects.filter(correo=(correo or "").strip().lower()).first()
        return self._recordar(self._uno(fila.id)) if fila else None

    def buscar_clientes(self, filtro: str) -> list[Cliente]:
        return self._cargar(self._filtrar(UsuarioOrm.objects.filter(tipo="CLIENTE"), filtro))  # type: ignore[return-value]

    def buscar_empleados(self, filtro: str) -> list[Empleado]:
        return self._cargar(self._filtrar(UsuarioOrm.objects.filter(tipo="EMPLEADO"), filtro))  # type: ignore[return-value]

    def buscar_distribuidores(self, filtro: str) -> list[Distribuidor]:
        return self._cargar(self._filtrar(UsuarioOrm.objects.filter(tipo="DISTRIBUIDOR"), filtro))  # type: ignore[return-value]

    def buscar_distribuidores_por_liquidar(self, fecha: date) -> list[Distribuidor]:
        """Con sus referidos, las suscripciones y los pagos de estos: ``liquidar`` los necesita (RN-26)."""
        filas = DistribuidorOrm.objects.filter(fecha_proxima_liquidacion__lte=fecha).select_related("usuario")
        return self._cargador().distribuidores(filas.order_by("pk"), con_referidos=True, con_suscripciones=True)

    @traducir_restauracion
    def restaurar(self, contenido: str) -> None:
        """Reinserta o actualiza el agregado respaldado; no vuelve a respaldar."""
        datos = de_json(contenido)
        escribir = self._escribir_insertar if datos["_operacion"] == "insertar" else self._escribir_actualizar
        with transaction.atomic():
            traducir_unico(lambda: escribir(datos))
        with self._cerrojo_mapa:
            self._mapa.clear()  # la BD cambió por fuera del mapa

    # --- consultas ------------------------------------------------------------------------------
    @staticmethod
    def _cargador() -> Cargador:
        return Cargador()

    def _uno(self, id: int) -> Usuario:
        return self._cargador().usuarios([id])[0]

    def _cargar(self, consulta) -> list[Usuario]:
        return self._cargador().usuarios(list(consulta.order_by("id").values_list("id", flat=True)))

    @staticmethod
    def _filtrar(consulta, filtro: str):
        texto = (filtro or "").strip()
        if not texto:
            return consulta
        return consulta.filter(
            Q(nombre__icontains=texto)
            | Q(correo__icontains=texto)
            | Q(empleado__documento__icontains=texto)
            | Q(distribuidor__documento__icontains=texto)
            | Q(distribuidor__codigo__icontains=texto)
        )

    # --- dominio -> datos (JSON-seguros) --------------------------------------------------------
    def _a_datos(self, u: Usuario, operacion: str) -> dict[str, Any]:
        con_ids = operacion != "insertar"

        def i(objeto) -> int | None:
            return objeto.id if con_ids and objeto is not None else None

        datos: dict[str, Any] = {
            "_operacion": operacion,
            "tipo": next(nombre for clase, nombre in _TIPOS if isinstance(u, clase)),
            "id": i(u),
            "nombre": u.nombre,
            "correo": u.correo,
            "telefono": u.telefono,
            "activo": u.activo,
            "fecha_registro": iso(u.fecha_registro),
            "fecha_modificacion": iso(u.fecha_modificacion),
            "cuenta": None,
        }
        if u.cuenta is not None:
            c = u.cuenta
            datos["cuenta"] = {
                "id": i(c),
                "identificador_externo": c.identificador_externo,
                "proveedor": c.proveedor,
                "fecha_vinculacion": iso(c.fecha_vinculacion),
                "ultimo_acceso": iso(c.ultimo_acceso),
            }
        if isinstance(u, Cliente):
            tarjeta = u.medio_pago
            if not isinstance(tarjeta, TarjetaCredito):
                raise ValidacionError("medioPago", "Solo se admiten tarjetas de crédito")
            if tarjeta.franquicia.id is None:
                raise ValidacionError("franquicia", "La franquicia debe venir del catálogo")
            datos["residencia"] = self._direccion_a_datos(u.residencia, i(u.residencia))
            datos["facturacion"] = self._direccion_a_datos(u.facturacion, i(u.facturacion))
            # El código de seguridad nunca se guarda ni se respalda (RN-12); el número viaja cifrado por el gestor.
            datos["medio_pago"] = {
                "id": i(tarjeta),
                "numero": tarjeta.numero,
                "vencimiento": iso(tarjeta.vencimiento),
                "id_franquicia": tarjeta.franquicia.id,
            }
            datos["id_distribuidor"] = u.distribuidor.id if u.distribuidor is not None else None
            if operacion == "insertar":
                # RT04: si la BD cae al registrar, el respaldo del cliente nuevo lleva su suscripción para que
                # ``restaurar`` recree ambos (en el flujo normal las suscripciones las inserta MapeadorSuscripcion).
                datos["suscripciones"] = [
                    self._suscripcion_a_datos(s)
                    for s in u.suscripciones
                    if s.paquete.id is not None and s.plan.id is not None
                ]
        elif isinstance(u, Empleado):
            datos.update(documento=u.documento, id_rol=u.rol.id)
        elif isinstance(u, Distribuidor):
            datos.update(
                documento=u.documento,
                codigo=u.codigo,
                categoria=categoria_a_columna(u.categoria),
                intentos_liquidacion=u.intentos_liquidacion,
                fecha_proxima_liquidacion=iso(u.fecha_proxima_liquidacion),
            )
        return datos

    @staticmethod
    def _suscripcion_a_datos(s) -> dict[str, Any]:
        return {
            "sitio": {"subdominio": s.sitio.subdominio, "plataforma": s.sitio.plataforma.value},
            "id_paquete": s.paquete.id,
            "id_plan": s.plan.id,
            "fecha_inicio": iso(s.fecha_inicio),
            "fecha_corte": iso(s.fecha_corte),
            "estado": s.estado.value,
            "intentos_fallidos": s.intentos_fallidos,
            "fecha_proximo_intento": iso(s.fecha_proximo_intento),
        }

    @staticmethod
    def _direccion_a_datos(d, id: int | None) -> dict[str, Any]:
        return {"id": id, "linea": d.linea, "ciudad": d.ciudad, "codigo_postal": d.codigo_postal, "pais": d.pais}

    @staticmethod
    def _asignar_ids(objeto: Usuario, datos: dict[str, Any]) -> None:
        """Copia al dominio los ids que asignó la BD (solo a los objetos que aún no tenían)."""
        pares = [(objeto, datos)]
        if objeto.cuenta is not None:
            pares.append((objeto.cuenta, datos["cuenta"]))
        if isinstance(objeto, Cliente):
            pares += [
                (objeto.residencia, datos["residencia"]),
                (objeto.facturacion, datos["facturacion"]),
                (objeto.medio_pago, datos["medio_pago"]),
            ]
        for destino, origen in pares:
            if destino.id is None and origen["id"] is not None:
                destino.id = origen["id"]

    # --- datos -> filas -------------------------------------------------------------------------
    def _escribir_insertar(self, d: dict[str, Any]) -> None:
        fila = UsuarioOrm(
            tipo=d["tipo"],
            nombre=d["nombre"],
            correo=d["correo"],
            telefono=d["telefono"],
            activo=d["activo"],
            fecha_registro=a_fecha_hora(d["fecha_registro"]),
            fecha_modificacion=a_fecha_hora(d["fecha_modificacion"]),
        )
        fila.save(force_insert=True)
        d["id"] = fila.id
        if d["tipo"] == "CLIENTE":
            for clave in ("residencia", "facturacion"):
                self._insertar_direccion(d[clave])
            self._insertar_tarjeta(d["medio_pago"])
            ClienteOrm(
                usuario_id=fila.id,
                residencia_id=d["residencia"]["id"],
                facturacion_id=d["facturacion"]["id"],
                medio_pago_id=d["medio_pago"]["id"],
                distribuidor_id=d["id_distribuidor"],
            ).save(force_insert=True)
        elif d["tipo"] == "EMPLEADO":
            EmpleadoOrm(usuario_id=fila.id, documento=d["documento"], rol_id=d["id_rol"]).save(force_insert=True)
        else:
            DistribuidorOrm(
                usuario_id=fila.id,
                documento=d["documento"],
                codigo=d["codigo"],
                categoria=d["categoria"],
                intentos_liquidacion=d["intentos_liquidacion"],
                fecha_proxima_liquidacion=a_fecha(d["fecha_proxima_liquidacion"]),
            ).save(force_insert=True)
        if d["cuenta"] is not None:
            self._insertar_cuenta(fila.id, d["cuenta"])
        for suscripcion in d.get("suscripciones", []):  # solo al restaurar un respaldo
            self._insertar_suscripcion(fila.id, suscripcion)

    @staticmethod
    def _insertar_suscripcion(id_titular: int, d: dict[str, Any]) -> None:
        sitio = d["sitio"]
        fila_sitio = SitioWebOrm(subdominio=sitio["subdominio"], plataforma=sitio["plataforma"])
        fila_sitio.save(force_insert=True)
        SuscripcionOrm(
            titular_id=id_titular,
            sitio_id=fila_sitio.id,
            paquete_id=d["id_paquete"],
            plan_id=d["id_plan"],
            fecha_inicio=a_fecha(d["fecha_inicio"]),
            fecha_corte=a_fecha(d["fecha_corte"]),
            estado=d["estado"],
            intentos_fallidos=d["intentos_fallidos"],
            fecha_proximo_intento=a_fecha(d["fecha_proximo_intento"]),
        ).save(force_insert=True)

    def _escribir_actualizar(self, d: dict[str, Any]) -> None:
        id = d["id"]
        actualizado(
            UsuarioOrm.objects.filter(id=id).update(
                nombre=d["nombre"],
                correo=d["correo"],
                telefono=d["telefono"],
                activo=d["activo"],
                fecha_modificacion=a_fecha_hora(d["fecha_modificacion"]),
            ),
            "el usuario",
            id,
        )
        if d["tipo"] == "EMPLEADO":
            EmpleadoOrm.objects.filter(usuario_id=id).update(documento=d["documento"], rol_id=d["id_rol"])
        elif d["tipo"] == "DISTRIBUIDOR":
            DistribuidorOrm.objects.filter(usuario_id=id).update(
                documento=d["documento"],
                codigo=d["codigo"],
                categoria=d["categoria"],
                intentos_liquidacion=d["intentos_liquidacion"],
                fecha_proxima_liquidacion=a_fecha(d["fecha_proxima_liquidacion"]),
            )
        else:
            self._actualizar_cliente(id, d)
        cuenta = d["cuenta"]
        if cuenta is not None:
            if cuenta["id"] is None:
                self._insertar_cuenta(id, cuenta)
            else:
                CuentaAccesoOrm.objects.filter(id=cuenta["id"]).update(
                    ultimo_acceso=a_fecha_hora(cuenta["ultimo_acceso"])
                )

    def _actualizar_cliente(self, id: int, d: dict[str, Any]) -> None:
        actual = ClienteOrm.objects.filter(usuario_id=id).first()
        if actual is None:
            raise NoEncontradoError(f"No existe el cliente {id}")
        obsoletos_direcciones: list[int] = []
        for clave, campo in (("residencia", "residencia_id"), ("facturacion", "facturacion_id")):
            direccion = d[clave]
            if direccion["id"] is None:
                obsoletos_direcciones.append(getattr(actual, campo))
                self._insertar_direccion(direccion)
            else:
                DireccionOrm.objects.filter(id=direccion["id"]).update(
                    linea=direccion["linea"],
                    ciudad=direccion["ciudad"],
                    codigo_postal=direccion["codigo_postal"],
                    pais=direccion["pais"],
                )
        medio = d["medio_pago"]
        medio_obsoleto = None
        if medio["id"] is None:
            medio_obsoleto = actual.medio_pago_id
            self._insertar_tarjeta(medio)
        else:
            algoritmo, cifrado = cifrar_numero(medio["numero"])
            TarjetaCreditoOrm.objects.filter(medio_id=medio["id"]).update(
                numero_cifrado=cifrado,
                algoritmo_cifrado=algoritmo,
                ultimos_digitos=medio["numero"][-4:],
                vencimiento=a_fecha(medio["vencimiento"]),
                franquicia_id=medio["id_franquicia"],
            )
        ClienteOrm.objects.filter(usuario_id=id).update(
            residencia_id=d["residencia"]["id"],
            facturacion_id=d["facturacion"]["id"],
            medio_pago_id=medio["id"],
            distribuidor_id=d["id_distribuidor"],
        )
        # Lo reemplazado ya no lo referencia nadie: no se conservan datos de tarjeta ni direcciones huérfanas.
        if medio_obsoleto is not None:
            TarjetaCreditoOrm.objects.filter(medio_id=medio_obsoleto).delete()
            MedioPagoOrm.objects.filter(id=medio_obsoleto).delete()
        if obsoletos_direcciones:
            DireccionOrm.objects.filter(id__in=obsoletos_direcciones).delete()

    @staticmethod
    def _insertar_direccion(d: dict[str, Any]) -> None:
        fila = DireccionOrm(linea=d["linea"], ciudad=d["ciudad"], codigo_postal=d["codigo_postal"], pais=d["pais"])
        fila.save(force_insert=True)
        d["id"] = fila.id

    def _insertar_tarjeta(self, m: dict[str, Any]) -> None:
        medio = MedioPagoOrm(tipo="TARJETA")
        medio.save(force_insert=True)
        algoritmo, cifrado = cifrar_numero(m["numero"])
        TarjetaCreditoOrm(
            medio_id=medio.id,
            numero_cifrado=cifrado,
            algoritmo_cifrado=algoritmo,
            ultimos_digitos=m["numero"][-4:],
            vencimiento=a_fecha(m["vencimiento"]),
            franquicia_id=m["id_franquicia"],
        ).save(force_insert=True)
        m["id"] = medio.id

    @staticmethod
    def _insertar_cuenta(id_titular: int, c: dict[str, Any]) -> None:
        fila = CuentaAccesoOrm(
            titular_id=id_titular,
            identificador_externo=c["identificador_externo"],
            proveedor=c["proveedor"],
            fecha_vinculacion=a_fecha_hora(c["fecha_vinculacion"]),
            ultimo_acceso=a_fecha_hora(c["ultimo_acceso"]),
        )
        fila.save(force_insert=True)
        c["id"] = fila.id


__all__ = ["RELACIONES_CLIENTE", "MapeadorUsuario"]
