"""CU-SOP-01..03 y RF-12 a RF-15: ``/tickets``. Datos de ``database/02_datos.sql`` (tickets 1 a 8; Soporte: Paola)."""

from datetime import date

import pytest

from tests.web.conftest import BASE, assert_error, cliente_en_sesion

TICKET = {"categoria": "RENDIMIENTO", "descripcion": "El sitio no carga"}


def registrar(http, **cambios):
    r = http.post(f"{BASE}/tickets", {**TICKET, **cambios}, format="json")
    assert r.status_code == 201, r.content
    return r.json()["id"]


def campos(r) -> dict[str, list[str]]:
    salida: dict[str, list[str]] = {}
    for c in r.json()["campos"]:
        clave, _, valor = c.partition(": ")
        salida.setdefault(clave, []).append(valor)
    return salida


def enrutar(http, id, escalar, observacion="Revisado"):
    cuerpo = {"escalar": escalar} if observacion is None else {"escalar": escalar, "observacion": observacion}
    return http.post(f"{BASE}/tickets/{id}/enrutamiento", cuerpo, format="json")


# --- SOP-01 (RN-22) ------------------------------------------------------------------------------
def test_cliente_registra_ticket_con_sitio_201(cliente_http, soporte):
    (sitio,) = cliente_http.get(f"{BASE}/clientes/me/sitios").json()
    id = registrar(cliente_http, categoria="CORREO", idSitio=sitio["id"])
    d = campos(soporte.get(f"{BASE}/tickets/{id}"))
    assert d["estado"] == ["ABIERTO"] and d["nivel"] == ["Soporte"] and d["categoria"] == ["CORREO"]
    assert d["sitio"] == ["tiendalaura.chibchaweb.co"] and d["reportante"] == ["Laura (cliente)"]
    assert "movimiento" not in d


def test_ticket_sin_sitio_y_con_categoria_legible_del_frontend(cliente_http, soporte):
    id = registrar(cliente_http, categoria="Base de datos", idSitio=None)
    d = campos(soporte.get(f"{BASE}/tickets/{id}"))
    assert d["categoria"] == ["BASE_DATOS"] and d["sitio"] == [""]


@pytest.mark.parametrize("categoria", ["Rendimiento", "Correo", "Base de datos", "Dominio", "Otra"])
def test_las_categorias_del_frontend_se_aceptan(cliente_http, categoria):
    registrar(cliente_http, categoria=categoria)


def test_cualquier_empleado_registra_ticket_rn22(gestion, soporte, admin):
    for http in (gestion, soporte, admin):
        registrar(http, descripcion="Mi equipo falla")


def test_un_empleado_no_puede_indicar_sitio_422(gestion, cliente_http):
    (sitio,) = cliente_http.get(f"{BASE}/clientes/me/sitios").json()
    assert_error(
        gestion.post(f"{BASE}/tickets", {**TICKET, "idSitio": sitio["id"]}, format="json"), 422, "VALIDACION", "idSitio"
    )


def test_el_sitio_debe_ser_del_cliente_422_regla_de_negocio(cliente_http):
    otro = cliente_en_sesion("otro@correo.co", sitio="otrositio")
    (ajeno,) = otro.get(f"{BASE}/clientes/me/sitios").json()
    assert_error(
        cliente_http.post(f"{BASE}/tickets", {**TICKET, "idSitio": ajeno["id"]}, format="json"), 422, "REGLA_NEGOCIO"
    )
    assert_error(
        cliente_http.post(f"{BASE}/tickets", {**TICKET, "idSitio": 999999}, format="json"), 422, "VALIDACION", "idSitio"
    )


def test_ticket_con_datos_invalidos(cliente_http):
    assert_error(
        cliente_http.post(f"{BASE}/tickets", {**TICKET, "descripcion": "  "}, format="json"),
        422,
        "VALIDACION",
        "descripcion",
    )
    assert_error(
        cliente_http.post(f"{BASE}/tickets", {**TICKET, "categoria": "OTRA COSA"}, format="json"),
        400, "SOLICITUD_INVALIDA", "categoria",
    )  # fmt: skip
    assert_error(
        cliente_http.post(f"{BASE}/tickets", {"categoria": "OTRA"}, format="json"),
        400,
        "SOLICITUD_INVALIDA",
        "descripcion",
    )
    assert_error(
        cliente_http.post(f"{BASE}/tickets", {**TICKET, "idSitio": "x"}, format="json"),
        400,
        "SOLICITUD_INVALIDA",
        "idSitio",
    )


def test_registrar_ticket_sin_sesion_401(anonimo):
    assert_error(anonimo.post(f"{BASE}/tickets", TICKET, format="json"), 401, "NO_AUTENTICADO")


def test_mis_tickets_solo_los_propios_recientes_primero(cliente_http, gestion):
    primero = registrar(cliente_http, categoria="CORREO")
    segundo = registrar(cliente_http, categoria="DOMINIO")
    registrar(gestion)
    filas = cliente_http.get(f"{BASE}/tickets/mios").json()
    assert filas == [
        {"id": segundo, "titulo": "DOMINIO", "subtitulo": "Soporte", "estado": "ABIERTO"},
        {"id": primero, "titulo": "CORREO", "subtitulo": "Soporte", "estado": "ABIERTO"},
    ]
    assert len(gestion.get(f"{BASE}/tickets/mios").json()) == 1


def test_mis_tickets_sin_sesion_401_y_vacio_si_no_hay(anonimo, cliente_http):
    assert_error(anonimo.get(f"{BASE}/tickets/mios"), 401, "NO_AUTENTICADO")
    assert cliente_http.get(f"{BASE}/tickets/mios").json() == []


# --- SOP-02 (RN-24) ------------------------------------------------------------------------------
ABIERTOS_DE_LA_SEMILLA = [8, 7, 6, 4, 3, 2, 1]  # no resueltos, del más reciente al más antiguo (el 5 está resuelto)


def test_rn24_bandeja_de_hoy_por_defecto_con_los_abiertos(cliente_http, soporte):
    id = registrar(cliente_http)
    resuelto = registrar(cliente_http, categoria="OTRA")
    assert enrutar(soporte, resuelto, False).status_code == 204
    hoy = date.today().isoformat()
    for consulta in ({}, {"fecha": hoy}):
        filas = soporte.get(f"{BASE}/tickets/diarios", consulta).json()
        # creados hoy y luego los abiertos de la semilla, del más reciente al más antiguo
        assert [f["id"] for f in filas] == [resuelto, id, *ABIERTOS_DE_LA_SEMILLA]
    assert filas[1] == {"id": id, "titulo": "RENDIMIENTO", "subtitulo": "Soporte", "estado": "ABIERTO"}


def test_rn24_otro_dia_solo_muestra_los_abiertos(cliente_http, soporte):
    abierto = registrar(cliente_http)
    resuelto = registrar(cliente_http)
    enrutar(soporte, resuelto, False)
    ids = [f["id"] for f in soporte.get(f"{BASE}/tickets/diarios", {"fecha": "2001-01-01"}).json()]
    assert ids == [abierto, *ABIERTOS_DE_LA_SEMILLA] and resuelto not in ids


def test_bandeja_con_fecha_invalida_es_400(soporte):
    assert_error(soporte.get(f"{BASE}/tickets/diarios", {"fecha": "ayer"}), 400, "SOLICITUD_INVALIDA", "fecha")


def test_solo_soporte_ve_la_bandeja_y_el_detalle(cliente_http, gestion, admin, anonimo, soporte):
    id = registrar(cliente_http)
    for ruta in (f"{BASE}/tickets/diarios", f"{BASE}/tickets/{id}"):
        for http in (cliente_http, gestion, admin):
            assert_error(http.get(ruta), 403, "SIN_PERMISO")
        assert_error(anonimo.get(ruta), 401, "NO_AUTENTICADO")
        assert soporte.get(ruta).status_code == 200


def test_detalle_de_ticket_inexistente_404(soporte):
    assert_error(soporte.get(f"{BASE}/tickets/999999"), 404, "NO_ENCONTRADO")


# --- SOP-03 (RN-23) ------------------------------------------------------------------------------
def test_rf14_escalar_204_con_pr_escalar_ticket_y_queda_trazabilidad(cliente_http, soporte):
    id = registrar(cliente_http)
    r = enrutar(soporte, id, True, "Pasa a gestión")
    assert r.status_code == 204 and not r.content
    d = campos(soporte.get(f"{BASE}/tickets/{id}"))
    assert d["estado"] == ["ESCALADO"] and d["nivel"] == ["Gestión"]  # lo dejó el trigger RN-14
    (movimiento,) = d["movimiento"]
    fecha, responsable, estado, nivel, observacion = movimiento.split("|")
    assert (responsable, estado, nivel, observacion) == ("Paola Cárdenas Niño", "ESCALADO", "Gestión", "Pasa a gestión")
    assert len(fecha) == 16


def test_rf14_escalar_un_ticket_de_la_semilla_de_nivel_1_a_2_y_luego_a_3(soporte):
    assert enrutar(soporte, 2, True, "Revisión del correo").status_code == 204
    assert campos(soporte.get(f"{BASE}/tickets/2"))["nivel"] == ["Gestión"]
    assert enrutar(soporte, 2, True, "Requiere desarrollo").status_code == 204
    d = campos(soporte.get(f"{BASE}/tickets/2"))
    assert d["nivel"] == ["Desarrollo"] and d["estado"] == ["ESCALADO"] and len(d["movimiento"]) == 3


def test_rf15_resolver_204_inserta_un_movimiento_resuelto_y_el_trigger_cierra_el_ticket(cliente_http, soporte):
    id = registrar(cliente_http)
    assert enrutar(soporte, id, False, "Resuelto").status_code == 204
    d = campos(soporte.get(f"{BASE}/tickets/{id}"))
    assert d["estado"] == ["RESUELTO"] and d["nivel"] == ["Soporte"]
    assert d["movimiento"][0].split("|")[1:] == ["Paola Cárdenas Niño", "RESUELTO", "Soporte", "Resuelto"]


def test_rf15_resolver_un_ticket_de_la_semilla_lo_saca_de_la_bandeja(soporte):
    assert enrutar(soporte, 4, False, "El DNS ya resuelve").status_code == 204
    assert 4 not in [f["id"] for f in soporte.get(f"{BASE}/tickets/bandeja", {"nivel": 1}).json()]
    assert campos(soporte.get(f"{BASE}/tickets/4"))["estado"] == ["RESUELTO"]


def test_rf14_el_ticket_3_ya_esta_en_el_ultimo_nivel_y_la_bd_responde_422_con_su_mensaje(soporte):
    r = enrutar(soporte, 3, True, "más arriba no hay")
    assert_error(r, 422, "REGLA_NEGOCIO")
    assert r.json()["mensaje"] == "El ticket 3 ya está en el nivel 3 (Desarrollo), el último nivel de servicio"
    assert len(campos(soporte.get(f"{BASE}/tickets/3"))["movimiento"]) == 2  # no se agregó otro


def test_rf14_el_ticket_5_resuelto_no_se_puede_escalar_422_con_el_mensaje_de_la_bd(soporte):
    r = enrutar(soporte, 5, True, "otra vez")
    assert_error(r, 422, "REGLA_NEGOCIO")
    assert r.json()["mensaje"] == "El ticket 5 ya está resuelto y no se puede escalar"


def test_rf15_resolver_dos_veces_es_409_estado_invalido(cliente_http, soporte):
    id = registrar(cliente_http)
    enrutar(soporte, id, False, "listo")
    assert_error(enrutar(soporte, id, False, "otra vez"), 409, "ESTADO_INVALIDO")
    assert_error(enrutar(soporte, 5, False, "ya estaba"), 409, "ESTADO_INVALIDO")


@pytest.mark.parametrize("observacion", [None, "", "   "])
def test_rn23_sin_observacion_es_422(cliente_http, soporte, observacion):
    id = registrar(cliente_http)
    assert_error(enrutar(soporte, id, True, observacion), 422, "VALIDACION", "observacion")
    d = campos(soporte.get(f"{BASE}/tickets/{id}"))
    assert d["estado"] == ["ABIERTO"] and "movimiento" not in d


def test_rn23_cuerpo_invalido_es_400(cliente_http, soporte):
    id = registrar(cliente_http)
    r = soporte.post(f"{BASE}/tickets/{id}/enrutamiento", {"observacion": "x"}, format="json")
    assert_error(r, 400, "SOLICITUD_INVALIDA", "escalar")


def test_rn23_ticket_inexistente_es_404(soporte):
    assert_error(enrutar(soporte, 999999, True), 404, "NO_ENCONTRADO")


# --- RF-13 bandeja por nivel ---------------------------------------------------------------------
BANDEJA = f"{BASE}/tickets/bandeja"


def test_rf13_bandeja_del_nivel_1_del_mas_antiguo_al_mas_reciente(soporte):
    filas = soporte.get(BANDEJA, {"nivel": 1}).json()
    assert [f["id"] for f in filas] == [2, 4, 6, 7, 8]  # el 5 está resuelto y el 1 y el 3 están en otros niveles
    assert filas[0] == {"id": 2, "titulo": "CORREO", "subtitulo": "Soporte", "estado": "ABIERTO"}


def test_rf13_bandejas_de_los_niveles_2_y_3_traen_escalados(soporte):
    assert soporte.get(BANDEJA, {"nivel": 2}).json() == [
        {"id": 1, "titulo": "RENDIMIENTO", "subtitulo": "Gestión", "estado": "ESCALADO"}
    ]
    assert soporte.get(BANDEJA, {"nivel": 3}).json() == [
        {"id": 3, "titulo": "BASE_DATOS", "subtitulo": "Desarrollo", "estado": "ESCALADO"}
    ]


def test_rf13_un_ticket_nuevo_llega_al_final_de_la_bandeja_del_nivel_1_y_al_escalar_cambia_de_bandeja(
    cliente_http, soporte
):
    id = registrar(cliente_http)
    assert [f["id"] for f in soporte.get(BANDEJA, {"nivel": 1}).json()][-1] == id
    enrutar(soporte, id, True, "a gestión")
    assert id not in [f["id"] for f in soporte.get(BANDEJA, {"nivel": 1}).json()]
    assert [f["id"] for f in soporte.get(BANDEJA, {"nivel": 2}).json()] == [1, id]


@pytest.mark.parametrize("consulta", [{}, {"nivel": ""}, {"nivel": 0}, {"nivel": 4}, {"nivel": "dos"}])
def test_rf13_nivel_ausente_o_invalido_es_422_validacion_en_nivel(soporte, consulta):
    assert_error(soporte.get(BANDEJA, consulta), 422, "VALIDACION", "nivel")


def test_rf13_solo_con_atender_tickets(cliente_http, gestion, admin, facturacion, anonimo, soporte):
    for http in (cliente_http, gestion, admin, facturacion):
        assert_error(http.get(BANDEJA, {"nivel": 1}), 403, "SIN_PERMISO")
    assert_error(anonimo.get(BANDEJA, {"nivel": 1}), 401, "NO_AUTENTICADO")
    assert soporte.get(BANDEJA, {"nivel": 1}).status_code == 200


def test_rf12_el_distribuidor_no_registra_tickets(distribuidor_http):
    assert_error(distribuidor_http.post(f"{BASE}/tickets", TICKET, format="json"), 422, "REGLA_NEGOCIO")


def test_rn23_solo_soporte_enruta(cliente_http, gestion, admin, anonimo):
    id = registrar(cliente_http)
    for http in (cliente_http, gestion, admin):
        assert_error(enrutar(http, id, True), 403, "SIN_PERMISO")
    assert_error(enrutar(anonimo, id, True), 401, "NO_AUTENTICADO")
