"""RF-09 a RF-11: ``/comisiones`` y ``/distribuidores/me/comisiones`` con los datos de ``database/02_datos.sql``.

La semilla trae 7 comisiones liquidadas (abril, agosto y septiembre de 2026) y deja octubre sin liquidar. Gestión
(``CALCULAR_COMISIONES`` y ``REGISTRAR_CHEQUES``) calcula y registra cheques; el distribuidor solo ve las suyas.
"""

import pytest

from tests.web.conftest import BASE, assert_error, empleado_en_sesion

COMISIONES = f"{BASE}/comisiones"
CALCULO = f"{BASE}/comisiones/calculo"
MIS_COMISIONES = f"{BASE}/distribuidores/me/comisiones"

CLAVES = {
    "id", "idDistribuidor", "distribuidor", "codigo", "mes", "fechaInicio", "fechaFin", "clientesReferidos",
    "categoria", "porcentaje", "base", "monto", "pagada", "cheque",
}  # fmt: skip


def calcular(http, mes="2026-10"):
    return http.post(CALCULO, {"mes": mes}, format="json")


def cheque(http, id, numero="CHQ-OCT-001", fecha="2026-11-03"):
    cuerpo = {k: v for k, v in {"numero": numero, "fechaEmision": fecha}.items() if v is not None}
    return http.post(f"{COMISIONES}/{id}/cheque", cuerpo, format="json")


def de_octubre(http):
    return {c["codigo"]: c for c in http.get(COMISIONES, {"mes": "2026-10"}).json()}


# --- GET /comisiones (RF-09, RF-10) ----------------------------------------------------------------
def test_listar_trae_las_siete_de_la_semilla_con_el_mes_descendente_y_luego_el_distribuidor(gestion):
    r = gestion.get(COMISIONES)
    assert r.status_code == 200
    assert [(c["mes"], c["distribuidor"]) for c in r.json()] == [
        ("2026-09", "Andina Digital Ltda."),
        ("2026-09", "Hostlatam S.A.S."),
        ("2026-09", "Lima Hosting Group S.A.C."),
        ("2026-08", "Andina Digital Ltda."),
        ("2026-08", "Hostlatam S.A.S."),
        ("2026-08", "Lima Hosting Group S.A.C."),
        ("2026-04", "Quito Web Partners"),
    ]
    assert set(r.json()[0]) == CLAVES


def test_la_comision_de_la_semilla_trae_base_monto_y_cheque(gestion):
    (c,) = [c for c in gestion.get(COMISIONES, {"mes": "2026-09"}).json() if c["codigo"] == "DIS-HLT01"]
    assert c == {
        "id": c["id"], "idDistribuidor": 1, "distribuidor": "Hostlatam S.A.S.", "codigo": "DIS-HLT01",
        "mes": "2026-09", "fechaInicio": "2026-09-01", "fechaFin": "2026-09-30", "clientesReferidos": 2,
        "categoria": "BASICO", "porcentaje": "0.10", "base": "35.00", "monto": "3.50", "pagada": True,
        "cheque": {"numero": "CHQ-2026-0132", "fechaEmision": "2026-10-05", "monto": "3.50"},
    }  # fmt: skip


def test_filtrar_por_mes_y_mes_invalido(gestion):
    assert [c["mes"] for c in gestion.get(COMISIONES, {"mes": "2026-04"}).json()] == ["2026-04"]
    assert gestion.get(COMISIONES, {"mes": "2026-07"}).json() == []
    assert gestion.get(COMISIONES, {"mes": "2026-10"}).json() == []  # octubre aún sin liquidar
    assert_error(gestion.get(COMISIONES, {"mes": "2026-13"}), 422, "VALIDACION", "mes")
    assert_error(gestion.get(COMISIONES, {"mes": "octubre"}), 422, "VALIDACION", "mes")


def test_listar_exige_calcular_comisiones_o_registrar_cheques(
    gestion, admin, soporte, facturacion, cliente_http, anonimo
):
    assert gestion.get(COMISIONES).status_code == 200
    for http in (admin, soporte, facturacion, cliente_http):
        assert_error(http.get(COMISIONES), 403, "SIN_PERMISO")
    assert_error(anonimo.get(COMISIONES), 401, "NO_AUTENTICADO")


# --- POST /comisiones/calculo (RF-09) --------------------------------------------------------------
def test_calcular_octubre_liquida_cuatro_distribuidores_y_el_trigger_pone_categoria_y_porcentaje(gestion):
    r = calcular(gestion)
    assert r.status_code == 201 and r.json() == {"mes": "2026-10", "liquidadas": 4}
    octubre = de_octubre(gestion)
    assert set(octubre) == {"DIS-HLT01", "DIS-AND02", "DIS-QWP04", "DIS-LHG05"}
    quito = octubre["DIS-QWP04"]
    assert (quito["base"], quito["monto"], quito["categoria"], quito["porcentaje"]) == (
        "108.00", "10.80", "BASICO", "0.10",
    )  # fmt: skip
    assert (octubre["DIS-HLT01"]["base"], octubre["DIS-HLT01"]["monto"], octubre["DIS-HLT01"]["clientesReferidos"]) == (
        "35.00", "3.50", 2,
    )  # fmt: skip
    assert all(c["pagada"] is False and c["cheque"] is None for c in octubre.values())


def test_calcular_dos_veces_el_mismo_mes_es_422_ya_fueron_calculadas(gestion):
    calcular(gestion)
    r = calcular(gestion)
    assert_error(r, 422, "REGLA_NEGOCIO")
    assert r.json()["mensaje"] == "Las comisiones de 2026-10 ya fueron calculadas"
    assert len(de_octubre(gestion)) == 4  # no se duplicó nada


def test_calcular_un_mes_ya_liquidado_de_la_semilla_es_422(gestion):
    r = calcular(gestion, "2026-09")
    assert_error(r, 422, "REGLA_NEGOCIO")
    assert r.json()["mensaje"] == "Las comisiones de 2026-09 ya fueron calculadas"


def test_calcular_un_mes_que_no_ha_terminado_es_422_con_el_mensaje_de_la_bd(gestion):
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT to_char(current_date, 'YYYY-MM')")
        mes_actual = cursor.fetchone()[0]
    r = calcular(gestion, mes_actual)
    assert_error(r, 422, "REGLA_NEGOCIO")
    assert f"El mes de {mes_actual} aún no ha terminado" in r.json()["mensaje"]


@pytest.mark.parametrize("mes", [None, "", "2026-13", "2026-10-01", "octubre", "26-10"])
def test_calcular_con_mes_de_formato_invalido_es_422_validacion_en_mes(gestion, mes):
    cuerpo = {} if mes is None else {"mes": mes}
    assert_error(gestion.post(CALCULO, cuerpo, format="json"), 422, "VALIDACION", "mes")


def test_calcular_exige_calcular_comisiones(admin, soporte, facturacion, cliente_http, distribuidor_http, anonimo):
    for http in (admin, soporte, facturacion, cliente_http, distribuidor_http):
        assert_error(calcular(http), 403, "SIN_PERMISO")
    assert_error(calcular(anonimo), 401, "NO_AUTENTICADO")


# --- POST /comisiones/{id}/cheque (RF-10) ----------------------------------------------------------
def test_registrar_cheque_201_a_nombre_del_distribuidor_y_por_el_monto_de_la_comision(gestion):
    calcular(gestion)
    hostlatam = de_octubre(gestion)["DIS-HLT01"]
    r = cheque(gestion, hostlatam["id"])
    assert r.status_code == 201
    assert r.json() == {"numero": "CHQ-OCT-001", "fechaEmision": "2026-11-03", "monto": "3.50"}
    pagada = de_octubre(gestion)["DIS-HLT01"]
    assert pagada["pagada"] is True and pagada["cheque"] == r.json()
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT beneficiario, monto FROM cheque WHERE numero = 'CHQ-OCT-001'")
        assert cursor.fetchone() == ("Hostlatam S.A.S.", 3.50)


def test_cheque_de_comision_inexistente_es_404(gestion):
    assert_error(cheque(gestion, 999999), 404, "NO_ENCONTRADO")


def test_cheque_de_una_comision_que_ya_tiene_cheque_es_409_estado_invalido(gestion):
    septiembre = [c for c in gestion.get(COMISIONES, {"mes": "2026-09"}).json() if c["codigo"] == "DIS-HLT01"][0]
    assert_error(cheque(gestion, septiembre["id"]), 409, "ESTADO_INVALIDO")
    calcular(gestion)
    id = de_octubre(gestion)["DIS-AND02"]["id"]
    assert cheque(gestion, id).status_code == 201
    assert_error(cheque(gestion, id, numero="CHQ-OCT-002"), 409, "ESTADO_INVALIDO")


def test_cheque_con_un_numero_que_ya_existe_es_409_duplicado_en_numero(gestion):
    calcular(gestion)
    id = de_octubre(gestion)["DIS-HLT01"]["id"]
    assert_error(cheque(gestion, id, numero="CHQ-2026-0132"), 409, "DUPLICADO", "numero")  # el de la semilla
    assert de_octubre(gestion)["DIS-HLT01"]["pagada"] is False


@pytest.mark.parametrize(
    ("numero", "fecha", "campo"),
    [
        ("", "2026-11-03", "numero"),
        ("   ", "2026-11-03", "numero"),
        (None, "2026-11-03", "numero"),
        ("X" * 31, "2026-11-03", "numero"),
        ("CHQ-1", None, "fechaEmision"),
        ("CHQ-1", "2026-10-30", "fechaEmision"),  # anterior al fin del periodo (31 de octubre)
    ],
)
def test_cheque_con_numero_o_fecha_invalidos_es_422_validacion(gestion, numero, fecha, campo):
    calcular(gestion)
    id = de_octubre(gestion)["DIS-HLT01"]["id"]
    assert_error(cheque(gestion, id, numero=numero, fecha=fecha), 422, "VALIDACION", campo)
    assert de_octubre(gestion)["DIS-HLT01"]["pagada"] is False


def test_el_numero_puede_tener_hasta_30_caracteres_y_la_fecha_ser_el_fin_del_periodo(gestion):
    calcular(gestion)
    id = de_octubre(gestion)["DIS-HLT01"]["id"]
    assert cheque(gestion, id, numero="X" * 30, fecha="2026-10-31").status_code == 201


def test_cheque_exige_registrar_cheques(admin, soporte, facturacion, cliente_http, distribuidor_http, anonimo, gestion):
    id = gestion.get(COMISIONES).json()[0]["id"]
    for http in (admin, soporte, facturacion, cliente_http, distribuidor_http):
        assert_error(cheque(http, id), 403, "SIN_PERMISO")
    assert_error(cheque(anonimo, id), 401, "NO_AUTENTICADO")


def test_cheque_con_fecha_mal_formada_es_400(gestion):
    r = gestion.post(f"{COMISIONES}/1/cheque", {"numero": "CHQ-1", "fechaEmision": "ayer"}, format="json")
    assert_error(r, 400, "SOLICITUD_INVALIDA", "fechaEmision")


def test_un_rol_con_solo_registrar_cheques_ve_las_comisiones_pero_no_las_calcula(gestion):
    """``GET /comisiones`` admite CALCULAR_COMISIONES o REGISTRAR_CHEQUES; el cálculo solo la primera."""
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("INSERT INTO rol (nombre) VALUES ('Tesorería') RETURNING id")
        (id_rol,) = cursor.fetchone()
        cursor.execute("INSERT INTO rol_operacion VALUES (%s, 'REGISTRAR_CHEQUES')", [id_rol])
        cursor.execute(
            "INSERT INTO usuario (tipo, nombre, correo) VALUES ('EMPLEADO', 'Tesorero', 't@chibchaweb.co') RETURNING id"
        )
        (id_usuario,) = cursor.fetchone()
        cursor.execute("INSERT INTO empleado (id, documento, id_rol) VALUES (%s, 'T-1', %s)", [id_usuario, id_rol])
    tesorero = empleado_en_sesion("t@chibchaweb.co")
    assert tesorero.get(COMISIONES).status_code == 200
    assert_error(calcular(tesorero), 403, "SIN_PERMISO")


# --- GET /distribuidores/me/comisiones (RF-11) -----------------------------------------------------
def test_el_distribuidor_ve_solo_sus_comisiones_con_el_mes_descendente(distribuidor_http):
    r = distribuidor_http.get(MIS_COMISIONES)
    assert r.status_code == 200
    assert [(c["mes"], c["codigo"], c["idDistribuidor"]) for c in r.json()] == [
        ("2026-09", "DIS-HLT01", 1),
        ("2026-08", "DIS-HLT01", 1),
    ]
    assert r.json()[0]["cheque"] == {"numero": "CHQ-2026-0132", "fechaEmision": "2026-10-05", "monto": "3.50"}
    assert set(r.json()[0]) == CLAVES


def test_el_distribuidor_ve_la_comision_nueva_y_su_estado_de_pago(distribuidor_http, gestion):
    calcular(gestion)
    nueva = distribuidor_http.get(MIS_COMISIONES).json()[0]
    assert (nueva["mes"], nueva["monto"], nueva["pagada"], nueva["cheque"]) == ("2026-10", "3.50", False, None)
    cheque(gestion, nueva["id"])
    assert distribuidor_http.get(MIS_COMISIONES).json()[0]["pagada"] is True


def test_un_distribuidor_sin_comisiones_recibe_lista_vacia():
    redes = empleado_en_sesion("comercial@redescaribe.co")  # Redes del Caribe (distribuidor 3): sin referidos
    assert redes.get(MIS_COMISIONES).json() == []


def test_cada_distribuidor_ve_las_suyas():
    andina = empleado_en_sesion("alianzas@andinadigital.com.co")
    assert [(c["mes"], c["codigo"], c["monto"]) for c in andina.get(MIS_COMISIONES).json()] == [
        ("2026-09", "DIS-AND02", "1.50"),
        ("2026-08", "DIS-AND02", "4.35"),
    ]


def test_las_comisiones_del_distribuidor_son_solo_para_distribuidores(gestion, admin, soporte, cliente_http, anonimo):
    for http in (gestion, admin, soporte, cliente_http):
        assert_error(http.get(MIS_COMISIONES), 403, "SIN_PERMISO")
    assert_error(anonimo.get(MIS_COMISIONES), 401, "NO_AUTENTICADO")
