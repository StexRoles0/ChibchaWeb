"""CU-DIS-01..04: ``/distribuidores``. Los administra el Administrador (``GESTIONAR_DISTRIBUIDORES``).

La semilla trae 5 distribuidores."""

import re

import pytest

from tests.web.conftest import BASE, assert_error, cliente_en_sesion

NUEVO = {
    "nombre": "Sur Digital",
    "documento": "800111222",
    "correo": "Contacto@SurDigital.co",
    "telefono": "6017778899",
}


def cuerpo(**cambios):
    return {**NUEVO, **cambios}


def crear(admin, **cambios):
    r = admin.post(f"{BASE}/distribuidores", cuerpo(**cambios), format="json")
    assert r.status_code == 201, r.content
    return r.json()


def campos(r) -> dict[str, str]:
    return dict(c.split(": ", 1) for c in r.json()["campos"])


# --- DIS-01 --------------------------------------------------------------------------------------
def test_listar_distribuidores_con_filtro(admin):
    todos = admin.get(f"{BASE}/distribuidores").json()
    assert [d["subtitulo"] for d in todos] == [
        "901456782-3 · DIS-HLT01 · 2 referidos",
        "900874310-1 · DIS-AND02 · 2 referidos",
        "901223587-6 · DIS-CAR03 · 0 referidos",
        "1792456789001 · DIS-QWP04 · 1 referidos",
        "20601234561 · DIS-LHG05 · 1 referidos",
    ]
    d = todos[1]
    assert d["titulo"] == "Andina Digital Ltda."
    assert admin.get(f"{BASE}/distribuidores", {"filtro": "and02"}).json() == [d]
    assert admin.get(f"{BASE}/distribuidores", {"filtro": "zzz"}).json() == []


def test_detalle_de_distribuidor_e_inexistente(admin, cliente_http):
    r = admin.get(f"{BASE}/distribuidores/2")
    assert r.status_code == 200 and campos(r)["codigo"] == "DIS-AND02" and campos(r)["referidos"] == "2"
    assert "categoria" not in campos(r)  # RN-11: la asigna el trigger al liquidar cada comisión
    assert_error(admin.get(f"{BASE}/distribuidores/999999"), 404, "NO_ENCONTRADO")
    assert_error(admin.get(f"{BASE}/distribuidores/{cliente_http.id_usuario}"), 404, "NO_ENCONTRADO")


def test_solo_gestion_administra_distribuidores(soporte, gestion, cliente_http, anonimo, admin):
    nuevo = crear(admin)
    pedidos = [
        ("get", f"{BASE}/distribuidores", None),
        ("post", f"{BASE}/distribuidores", cuerpo()),
        ("get", f"{BASE}/distribuidores/{nuevo['id']}", None),
        ("put", f"{BASE}/distribuidores/{nuevo['id']}", cuerpo()),
        ("delete", f"{BASE}/distribuidores/{nuevo['id']}", None),
    ]
    for verbo, ruta, datos in pedidos:
        extra = {"data": datos, "format": "json"} if datos else {}
        for http in (soporte, gestion, cliente_http):
            assert_error(getattr(http, verbo)(ruta, **extra), 403, "SIN_PERMISO")
        assert_error(getattr(anonimo, verbo)(ruta, **extra), 401, "NO_AUTENTICADO")


# --- DIS-02 (RN-15) ------------------------------------------------------------------------------
def test_rn15_crear_distribuidor_devuelve_id_y_codigo_generado(admin):
    nuevo = crear(admin)
    assert set(nuevo) == {"id", "codigo"} and re.fullmatch(r"DIS-[A-Z0-9]{6}", nuevo["codigo"])
    detalle = campos(admin.get(f"{BASE}/distribuidores/{nuevo['id']}"))
    assert (detalle["codigo"], detalle["activo"], detalle["correo"]) == (
        nuevo["codigo"],
        "true",
        "contacto@surdigital.co",
    )
    assert nuevo["codigo"] in admin.get(f"{BASE}/distribuidores", {"filtro": "800111222"}).json()[0]["subtitulo"]


def test_rn15_dos_distribuidores_tienen_codigos_distintos(admin):
    a = crear(admin)
    b = crear(admin, documento="800333444", correo="otro@surdigital.co")
    assert a["codigo"] != b["codigo"]


@pytest.mark.parametrize(
    ("cambios", "campo"),
    [
        ({"nombre": ""}, "nombre"),
        ({"correo": "x"}, "correo"),
        ({"telefono": "a"}, "telefono"),
        ({"documento": "!"}, "documento"),
    ],
)
def test_crear_distribuidor_con_datos_invalidos_es_422(admin, cambios, campo):
    assert_error(admin.post(f"{BASE}/distribuidores", cuerpo(**cambios), format="json"), 422, "VALIDACION", campo)
    assert len(admin.get(f"{BASE}/distribuidores").json()) == 5  # los de la semilla: no se creó ninguno


def test_crear_distribuidor_con_cuerpo_incompleto_es_400(admin):
    sin_documento = {k: v for k, v in NUEVO.items() if k != "documento"}
    assert_error(
        admin.post(f"{BASE}/distribuidores", sin_documento, format="json"), 400, "SOLICITUD_INVALIDA", "documento"
    )


def test_crear_distribuidor_duplicado_es_409(admin):
    crear(admin)
    assert_error(admin.post(f"{BASE}/distribuidores", cuerpo(documento="1"), format="json"), 409, "DUPLICADO", "correo")
    assert_error(
        admin.post(f"{BASE}/distribuidores", cuerpo(correo="x@y.co"), format="json"), 409, "DUPLICADO", "documento"
    )
    assert_error(  # el correo es único entre todos los usuarios
        admin.post(f"{BASE}/distribuidores", cuerpo(correo="pcardenas@chibchaweb.co", documento="2"), format="json"),
        409, "DUPLICADO", "correo",
    )  # fmt: skip


def test_el_codigo_generado_sirve_en_el_registro_de_un_cliente(admin):
    nuevo = crear(admin)
    cliente_en_sesion("referido@correo.co", sitio="referido", codigoDistribuidor=nuevo["codigo"])
    assert (
        f"{nuevo['codigo']} · 1 referidos"
        in admin.get(f"{BASE}/distribuidores", {"filtro": nuevo["codigo"]}).json()[0]["subtitulo"]
    )


# --- DIS-03 --------------------------------------------------------------------------------------
def test_modificar_distribuidor_204_y_el_codigo_no_cambia(admin):
    nuevo = crear(admin)
    r = admin.put(
        f"{BASE}/distribuidores/{nuevo['id']}", cuerpo(nombre="Sur Digital SAS", telefono="6010000000"), format="json"
    )
    assert r.status_code == 204 and not r.content
    detalle = campos(admin.get(f"{BASE}/distribuidores/{nuevo['id']}"))
    assert (detalle["nombre"], detalle["telefono"], detalle["codigo"]) == (
        "Sur Digital SAS",
        "6010000000",
        nuevo["codigo"],
    )


def test_modificar_distribuidor_con_datos_de_otro_o_invalidos(admin):
    nuevo = crear(admin)
    assert_error(
        admin.put(f"{BASE}/distribuidores/{nuevo['id']}", cuerpo(documento="901456782-3"), format="json"),
        409, "DUPLICADO", "documento",
    )  # fmt: skip
    assert_error(
        admin.put(f"{BASE}/distribuidores/{nuevo['id']}", cuerpo(correo="pcardenas@chibchaweb.co"), format="json"),
        409, "DUPLICADO", "correo",
    )  # fmt: skip
    assert_error(
        admin.put(f"{BASE}/distribuidores/{nuevo['id']}", cuerpo(telefono="x"), format="json"),
        422,
        "VALIDACION",
        "telefono",
    )


def test_modificar_distribuidor_inexistente_404_e_inactivo_409(admin):
    assert_error(admin.put(f"{BASE}/distribuidores/999999", cuerpo(), format="json"), 404, "NO_ENCONTRADO")
    nuevo = crear(admin)
    admin.delete(f"{BASE}/distribuidores/{nuevo['id']}")
    assert_error(admin.put(f"{BASE}/distribuidores/{nuevo['id']}", cuerpo(), format="json"), 409, "ESTADO_INVALIDO")


# --- DIS-04 --------------------------------------------------------------------------------------
def test_eliminar_distribuidor_es_baja_logica_204_e_idempotente(admin):
    nuevo = crear(admin)
    r = admin.delete(f"{BASE}/distribuidores/{nuevo['id']}")
    assert r.status_code == 204 and not r.content
    assert campos(admin.get(f"{BASE}/distribuidores/{nuevo['id']}"))["activo"] == "false"
    assert admin.delete(f"{BASE}/distribuidores/{nuevo['id']}").status_code == 204


def test_un_distribuidor_dado_de_baja_ya_no_sirve_como_codigo_de_referido_rn13(admin, anonimo):
    from tests.web.conftest import cuerpo_registro, entrar

    nuevo = crear(admin)
    admin.delete(f"{BASE}/distribuidores/{nuevo['id']}")
    entrar(anonimo, "tarde@correo.co")
    r = anonimo.post(f"{BASE}/auth/registro", cuerpo_registro(codigoDistribuidor=nuevo["codigo"]), format="json")
    assert_error(r, 422, "VALIDACION", "codigoDistribuidor")


def test_eliminar_distribuidor_inexistente_o_de_otro_tipo_es_404(admin, cliente_http):
    assert_error(admin.delete(f"{BASE}/distribuidores/999999"), 404, "NO_ENCONTRADO")
    assert_error(admin.delete(f"{BASE}/distribuidores/{cliente_http.id_usuario}"), 404, "NO_ENCONTRADO")
