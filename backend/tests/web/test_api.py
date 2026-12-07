"""Flujo principal de cada caso de uso contra PostgreSQL (docs/api.md)."""

from datetime import date

from rest_framework.test import APIClient

from tests.web.conftest import BASE, PAGO, PERFIL, assert_error, cuerpo_registro, entrar


def test_auth_registro_completo_abre_la_sesion(anonimo):
    assert entrar(anonimo, "nueva@correo.co").json()["registrado"] is False
    assert anonimo.get(f"{BASE}/auth/sesion").json()["registrado"] is False  # identidad pendiente
    cuerpo = cuerpo_registro("nueva")
    assert anonimo.post(f"{BASE}/auth/registro/validacion", {"perfil": PERFIL}, format="json").json()["valido"]
    malo = anonimo.post(
        f"{BASE}/auth/registro/validacion-pago", {"pago": {**PAGO, "codigoPostalFacturacion": "1"}}, format="json"
    )
    assert malo.status_code == 200 and malo.json()["errores"][0].startswith("codigoPostalFacturacion:")
    codigo = anonimo.post(
        f"{BASE}/auth/registro/codigo-distribuidor", {"codigoDistribuidor": "DIS-NOEXISTE"}, format="json"
    )
    assert codigo.json() == {"valido": False}
    creada = anonimo.post(f"{BASE}/auth/registro", cuerpo, format="json")
    assert creada.status_code == 201 and creada.json()["exito"] and creada.json()["enContingencia"] is False
    sesion = anonimo.get(f"{BASE}/auth/sesion").json()
    assert (
        sesion["registrado"]
        and sesion["tipoUsuario"] == "CLIENTE"
        and sesion["idUsuario"] == creada.json()["idGenerado"]
    )
    assert anonimo.get(f"{BASE}/catalogo/planes").json()["registros"][2] == "3|Semestral|6|0.10"


def test_auth_registro_con_tarjeta_rechazada_es_200_exito_false(anonimo):
    entrar(anonimo, "rechazo@correo.co")
    r = anonimo.post(
        f"{BASE}/auth/registro", cuerpo_registro("rechazo", numeroTarjeta="4242424242420002"), format="json"
    )
    assert r.status_code == 200 and r.json()["exito"] is False and "numeroTarjeta" in r.json()["mensaje"]


def test_auth_tres_intentos_fallidos_bloquean_el_acceso(anonimo):
    for _ in range(2):
        assert_error(entrar(anonimo, "x@correo.co", prefijo="malo"), 401, "AUTORIZACION_FALLIDA")
    assert_error(entrar(anonimo, "x@correo.co", prefijo="malo"), 403, "ACCESO_BLOQUEADO")
    assert_error(anonimo.get(f"{BASE}/auth/oauth/inicio", {"correo": "x@correo.co"}), 403, "ACCESO_BLOQUEADO")


def test_clientes_perfil_modificar_verificar_y_eliminar(cliente_http):
    me = cliente_http.get(f"{BASE}/clientes/me").json()
    assert me["datosPago"]["numeroTarjeta"] == "•••• 4242" and me["datosPersonales"]["sitio"] == "tiendalaura"
    assert cliente_http.post(f"{BASE}/clientes/me/validacion-perfil", me["datosPersonales"], format="json").json()[
        "valido"
    ]
    cambios = {"datosPersonales": {**me["datosPersonales"], "telefono": "3109998888"}}
    assert cliente_http.patch(f"{BASE}/clientes/me", cambios, format="json").json()["exito"]
    assert cliente_http.get(f"{BASE}/clientes/me").json()["datosPersonales"]["telefono"] == "3109998888"
    malo = cliente_http.post(f"{BASE}/clientes/me/verificacion-correo", {"correoIngresado": "otro@x.co"}, format="json")
    assert malo.json()["valido"] is False
    ok = cliente_http.post(
        f"{BASE}/clientes/me/verificacion-correo", {"correoIngresado": "laura@correo.co"}, format="json"
    )
    assert ok.json()["valido"]
    assert cliente_http.delete(f"{BASE}/clientes/me").json()["exito"]
    assert cliente_http.get(f"{BASE}/clientes/me").status_code == 401  # la sesión se cerró


def test_gestion_empleados_y_distribuidores(gestion, cliente_http):
    roles = gestion.get(f"{BASE}/catalogo/roles").json()["registros"]
    assert roles[0].endswith("Gestión") or "|" in roles[0]
    emp = {
        "nombre": "Eva Soporte",
        "documento": "E-77",
        "correo": "eva@chibchaweb.co",
        "telefono": "3001",
        "idCargo": 2,
    }
    assert gestion.post(f"{BASE}/empleados/validacion", emp, format="json").json()["valido"]
    creado = gestion.post(f"{BASE}/empleados", emp, format="json")
    assert creado.status_code == 201 and creado.json()["exito"]
    id_emp = creado.json()["idGenerado"]
    repetido = gestion.post(f"{BASE}/empleados", emp, format="json")
    assert repetido.status_code == 200 and repetido.json()["exito"] is False
    assert gestion.put(f"{BASE}/empleados/{id_emp}", {**emp, "telefono": "3002"}, format="json").json()["exito"]
    assert gestion.delete(f"{BASE}/empleados/{id_emp}").json()["exito"]
    assert gestion.delete(f"{BASE}/empleados/{id_emp}").json()["exito"] is False

    dis = {"nombre": "Dora Dist", "documento": "NIT-9", "correo": "dora@correo.co", "telefono": "3001"}
    id_dis = gestion.post(f"{BASE}/distribuidores", dis, format="json").json()["idGenerado"]
    detalle = gestion.get(f"{BASE}/consultas/DISTRIBUIDOR/{id_dis}").json()["detalleRegistro"]
    assert any(c.startswith("codigo: DIS-") for c in detalle) and "categoria: Básico" in detalle
    assert gestion.put(f"{BASE}/distribuidores/{id_dis}", {**dis, "telefono": "3003"}, format="json").json()["exito"]
    assert gestion.delete(f"{BASE}/distribuidores/{id_dis}").json()["exito"]
    assert any(
        f.startswith(f"{id_dis}|Dora Dist|DIS-")
        for f in gestion.get(f"{BASE}/consultas/DISTRIBUIDOR").json()["registros"]
    )
    assert_error(cliente_http.post(f"{BASE}/empleados", emp, format="json"), 403, "SIN_PERMISO")


def test_consultas_listado_y_detalle_del_administrador(admin, cliente_http):
    listado = admin.get(f"{BASE}/consultas/CLIENTE").json()["registros"]
    assert any("|laura@correo.co|true" in fila for fila in listado)
    detalle = admin.get(f"{BASE}/consultas/CLIENTE/{cliente_http.id_usuario}").json()["detalleRegistro"]
    assert "plataforma: UNIX" in detalle and "tarjeta: VISA •••• 4242" in detalle
    assert_error(admin.get(f"{BASE}/consultas/CLIENTE/999999"), 404, "NO_ENCONTRADO")


def test_dominios_validar_registrar_y_enviar(cliente_http):
    solicitud = {"nombre": "TiendaLaura", "extension": ".co"}
    assert cliente_http.post(f"{BASE}/dominios/solicitudes/validacion", solicitud, format="json").json()["valido"]
    creada = cliente_http.post(f"{BASE}/dominios/solicitudes", solicitud, format="json")
    assert creada.status_code == 201 and creada.json()["exito"]
    envio = cliente_http.post(f"{BASE}/dominios/solicitudes/envio", solicitud, format="json").json()
    assert envio["exito"] and "<dominio><nombre>tiendalaura</nombre>" in envio["xmlGenerado"]
    assert envio["solicitud"]["nombre"] == "TiendaLaura"
    caido = {"nombre": "caida", "extension": ".com"}
    cliente_http.post(f"{BASE}/dominios/solicitudes", caido, format="json")
    assert cliente_http.post(f"{BASE}/dominios/solicitudes/envio", caido, format="json").json()["exito"] is False


def test_soporte_registrar_escalar_y_resolver(cliente_http, soporte):
    ticket = {"categoria": "RENDIMIENTO", "descripcion": "El sitio responde lento"}
    assert cliente_http.post(f"{BASE}/tickets/validacion", ticket, format="json").json()["valido"]
    creado = cliente_http.post(f"{BASE}/tickets", ticket, format="json")
    assert creado.status_code == 201
    id_ticket = creado.json()["idGenerado"]
    hoy = soporte.get(f"{BASE}/tickets/diarios", {"fecha": date.today().isoformat()}).json()["registros"]
    assert any(fila.startswith(f"{id_ticket}|RENDIMIENTO|Soporte|ABIERTO|") for fila in hoy)
    sin_obs = soporte.post(f"{BASE}/tickets/{id_ticket}/resolver", {"observacion": ""}, format="json")
    assert sin_obs.status_code == 200 and sin_obs.json()["exito"] is False
    assert soporte.post(f"{BASE}/tickets/{id_ticket}/escalar", {"observacion": "A gestión"}, format="json").json()[
        "exito"
    ]
    assert soporte.post(f"{BASE}/tickets/{id_ticket}/resolver", {"observacion": "Listo"}, format="json").json()["exito"]
    detalle = soporte.get(f"{BASE}/consultas/TICKET/{id_ticket}").json()["detalleRegistro"]
    assert "estado: RESUELTO" in detalle and sum(c.startswith("movimiento: ") for c in detalle) == 2


def test_migracion_simular_ejecutar_y_reportar(admin):
    sim = admin.post(f"{BASE}/migraciones/simulacion", format="json")
    assert sim.status_code == 201 and sim.json()["exito"]
    id_proceso = sim.json()["idProceso"]
    log = admin.get(f"{BASE}/migraciones/{id_proceso}/log").json()
    assert (log["registrosValidos"], log["registrosInvalidos"]) == (15, 17)
    assert_error(admin.get(f"{BASE}/migraciones/{id_proceso}/reporte"), 404, "NO_ENCONTRADO")
    ejecucion = admin.post(f"{BASE}/migraciones/{id_proceso}/ejecucion", format="json").json()
    assert ejecucion["exito"] and ejecucion["estado"] == "EJECUTADA"
    assert admin.get(f"{BASE}/migraciones/{id_proceso}/reporte").json()["clientesMigrados"] > 0
    otra = admin.post(f"{BASE}/migraciones/simulacion", format="json").json()["idProceso"]
    assert admin.post(f"{BASE}/migraciones/{otra}/cancelacion", format="json").json()["exito"]
    repetida = admin.post(f"{BASE}/migraciones/{otra}/ejecucion", format="json")
    assert repetida.status_code == 200 and repetida.json()["exito"] is False


def test_contingencia_algoritmo_y_sincronizacion_sin_pendientes(admin):
    r = admin.put(f"{BASE}/contingencia/algoritmo", {"nombre": "Twofish"}, format="json")
    assert r.status_code == 200 and r.json()["exito"]
    assert admin.put(f"{BASE}/contingencia/algoritmo", {"nombre": "Blowfish"}, format="json").json()["exito"] is False
    sync = admin.post(f"{BASE}/contingencia/sincronizacion", format="json")
    assert sync.status_code == 200 and sync.json()["exito"]
    assert_error(APIClient().post(f"{BASE}/contingencia/sincronizacion", format="json"), 401, "NO_AUTENTICADO")
