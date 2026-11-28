"""MapeadorUsuario: ida y vuelta de cada subtipo y cada método del repositorio."""

from datetime import date

import pytest
from django.conf import settings
from django.db import DatabaseError, connection, transaction

from chibchaweb.dominio.cuentas import Cliente, Distribuidor, Empleado, TarjetaCredito
from chibchaweb.dominio.errores import DuplicadoError, NoEncontradoError
from chibchaweb.dominio.integraciones import IdentidadExterna


def test_cliente_ida_y_vuelta(usuarios, cliente, catalogo):
    assert cliente.id is not None and cliente.residencia.id and cliente.medio_pago.id and cliente.cuenta.id
    leido = usuarios.buscar_por_id(cliente.id)
    assert isinstance(leido, Cliente) and leido is not cliente
    assert (leido.nombre, leido.correo, leido.telefono, leido.activo) == (
        cliente.nombre,
        cliente.correo,
        cliente.telefono,
        True,
    )
    assert leido.fecha_registro == cliente.fecha_registro and leido.fecha_modificacion == cliente.fecha_modificacion
    assert (leido.residencia.linea, leido.residencia.ciudad, leido.residencia.codigo_postal, leido.residencia.pais) == (
        "Calle 10 # 5-20",
        "Bogotá",
        "110111",
        "Colombia",
    )
    assert leido.facturacion.codigo_postal == "110231" and leido.facturacion.id != leido.residencia.id
    tarjeta = leido.medio_pago
    assert isinstance(tarjeta, TarjetaCredito)
    assert tarjeta.numero == "4242424242424242" and tarjeta.vencimiento == date(2030, 12, 1)
    assert tarjeta.franquicia.nombre == "VISA" and tarjeta.codigo_seguridad is None
    assert leido.cuenta.identificador_externo == "dev|laura@correo.co" and leido.cuenta.proveedor == "dev"
    assert leido.cuenta.fecha_vinculacion == cliente.cuenta.fecha_vinculacion and leido.cuenta.titular is leido
    assert leido.distribuidor is None and leido.suscripciones == ()


def test_numero_de_tarjeta_se_guarda_cifrado_con_pgcrypto_y_sin_codigo(usuarios, cliente):
    """RNF-02: ``pgp_sym_encrypt`` (AES-256) con la clave de settings; el código de seguridad no tiene columna."""
    with connection.cursor() as c:
        c.execute(
            "SELECT numero_cifrado, algoritmo_cifrado, ultimos_digitos FROM tarjeta_credito WHERE id=%s",
            [cliente.medio_pago.id],
        )
        cifrado, algoritmo, ultimos = c.fetchone()
        c.execute("SELECT column_name FROM information_schema.columns WHERE table_name='tarjeta_credito'")
        columnas = {f[0] for f in c.fetchall()}
    assert "4242424242424242" not in cifrado and algoritmo == "AES-256" and ultimos == "4242"
    assert not any("codigo" in col or "cvv" in col for col in columnas)
    with connection.cursor() as c:  # se descifra en la BD con la misma clave y no con otra
        c.execute(
            "SELECT pgp_sym_decrypt(decode(numero_cifrado, 'base64'), %s) FROM tarjeta_credito WHERE id=%s",
            [settings.CLAVE_PGP, cliente.medio_pago.id],
        )
        assert c.fetchone()[0] == "4242424242424242"
        with pytest.raises(DatabaseError), transaction.atomic():
            c.execute(
                "SELECT pgp_sym_decrypt(decode(numero_cifrado, 'base64'), 'otra-clave') FROM tarjeta_credito "
                "WHERE id=%s",
                [cliente.medio_pago.id],
            )


def test_la_clave_pgp_sale_de_settings(usuarios, nuevo_cliente, settings):
    settings.CLAVE_PGP = "clave-de-prueba-xyz"
    c = nuevo_cliente(correo="clave@correo.co")
    usuarios.insertar(c)
    assert usuarios.buscar_por_id(c.id).medio_pago.numero == "4242424242424242"
    settings.CLAVE_PGP = "chibcha-demo-2026"
    with pytest.raises(RuntimeError, match="CLAVE_PGP"), transaction.atomic():  # con otra clave no se descifra
        usuarios.buscar_por_id(c.id)


def test_las_tarjetas_de_la_semilla_se_leen_y_se_actualizan_con_pgcrypto(usuarios):
    """Clientes 12 a 19 de 02_datos.sql: la tarjeta cifrada con pgp_sym_encrypt se descifra al cargar."""
    clientes = usuarios.buscar_clientes("")
    assert [c.id for c in clientes] == list(range(12, 20))
    laura = usuarios.buscar_por_id(12)
    assert laura.nombre == "Laura Méndez Ruiz" and laura.correo == "laura.mendez@gmail.com"
    assert laura.medio_pago.franquicia.nombre == "VISA" and laura.medio_pago.numero.endswith("1111")
    assert laura.medio_pago.vencimiento == date(2028, 7, 31)
    assert all(c.medio_pago.numero.isdigit() for c in clientes)
    diego = usuarios.buscar_por_id(14)  # tarjeta vencida
    assert diego.medio_pago.vencimiento == date(2026, 10, 31) and not diego.medio_pago.esta_vigente(date(2026, 11, 2))
    usuarios.actualizar(laura)  # la reescribe cifrada con pgcrypto
    assert usuarios.buscar_por_id(12).medio_pago.numero == laura.medio_pago.numero


def test_una_fila_con_otro_algoritmo_se_lee_con_el_gestor_anterior(usuarios, cliente, gestor):
    """Las filas con otro ``algoritmo_cifrado`` siguen leyéndose con el gestor de cifrado anterior."""
    cifrado = gestor.algoritmos[0].cifrar("4242424242424242")
    with connection.cursor() as cur:
        cur.execute(
            "UPDATE tarjeta_credito SET numero_cifrado=%s, algoritmo_cifrado=%s WHERE id=%s",
            [cifrado, gestor.algoritmos[0].nombre(), cliente.medio_pago.id],
        )
    assert usuarios.buscar_por_id(cliente.id).medio_pago.numero == "4242424242424242"


def test_cliente_con_distribuidor_y_referidos(usuarios, nuevo_cliente, distribuidor):
    c = nuevo_cliente(correo="ref@correo.co")
    c.asociar_distribuidor(distribuidor)
    distribuidor.agregar_referido(c)
    usuarios.insertar(c)
    leido = usuarios.buscar_por_id(c.id)
    assert leido.distribuidor.id == distribuidor.id and leido.distribuidor.codigo == "DIS-TEST01"
    raiz = usuarios.buscar_distribuidor_por_codigo("DIS-TEST01")
    assert isinstance(raiz, Distribuidor) and raiz.cantidad_referidos() == 1
    assert raiz.referidos[0].id == c.id and raiz.referidos[0].distribuidor is raiz


def test_empleado_y_distribuidor_ida_y_vuelta(usuarios, catalogo, distribuidor):
    rol = catalogo.buscar_rol(3)
    e = Empleado("Nuevo Emp", "nuevo@chibchaweb.co", "3001", "E-9", rol)
    usuarios.insertar(e)
    leido = usuarios.buscar_por_id(e.id)
    assert isinstance(leido, Empleado) and leido.documento == "E-9" and leido.rol.nombre == "Soporte"
    assert leido.puede_realizar("ATENDER_TICKETS") and not leido.puede_realizar("CALCULAR_COMISIONES")
    d = usuarios.buscar_por_id(distribuidor.id)
    assert isinstance(d, Distribuidor) and (d.documento, d.codigo) == ("900999111", "DIS-TEST01")


def test_actualizar_cliente_cambia_direcciones_tarjeta_y_cuenta(usuarios, cliente, catalogo):
    from chibchaweb.dominio.cuentas import Direccion

    id_residencia, id_medio = cliente.residencia.id, cliente.medio_pago.id
    cliente.nombre = "Laura G."
    cliente.telefono = "3111111111"
    cliente.residencia = Direccion("Av 1 # 2-3", "Medellín", "050001")
    cliente.medio_pago = TarjetaCredito(
        "5555555555554444", date(2031, 1, 1), catalogo.buscar_franquicia("MASTERCARD"), "999"
    )
    cliente.cuenta.registrar_acceso()
    usuarios.actualizar(cliente)
    assert cliente.residencia.id not in (None, id_residencia) and cliente.medio_pago.id not in (None, id_medio)
    leido = usuarios.buscar_por_id(cliente.id)
    assert leido.nombre == "Laura G." and leido.telefono == "3111111111"
    assert leido.residencia.ciudad == "Medellín" and leido.medio_pago.numero == "5555555555554444"
    assert leido.medio_pago.franquicia.nombre == "MASTERCARD"
    assert leido.cuenta.ultimo_acceso == cliente.cuenta.ultimo_acceso
    assert not usuarios.existe(0) and usuarios.existe(cliente.id)
    with connection.cursor() as c:  # lo reemplazado no queda guardado
        c.execute("SELECT count(*) FROM direccion WHERE id=%s", [id_residencia])
        assert c.fetchone()[0] == 0
        c.execute("SELECT count(*) FROM medio_pago WHERE id=%s", [id_medio])
        assert c.fetchone()[0] == 0


def test_actualizar_vincula_cuenta_de_empleado(usuarios, catalogo):
    nuevo = Empleado("Nuevo Soporte", "nsoporte@chibchaweb.co", "3001", "E-77", catalogo.buscar_rol(3))
    usuarios.insertar(nuevo)
    nuevo.vincular_cuenta(IdentidadExterna("dev|nsoporte@chibchaweb.co", "S", "nsoporte@chibchaweb.co", True))
    usuarios.actualizar(nuevo)
    leido = usuarios.buscar_por_id(nuevo.id)
    assert leido.cuenta.identificador_externo == "dev|nsoporte@chibchaweb.co" and leido.cuenta.titular is leido


def test_rf11_el_distribuidor_vincula_su_cuenta_y_se_reencuentra_por_ella(usuarios):
    """Primer ingreso del distribuidor de la semilla: se vincula por correo y luego se busca por su ``sub``."""
    hostlatam = usuarios.buscar_por_correo("contacto@hostlatam.co")
    assert isinstance(hostlatam, Distribuidor) and hostlatam.cuenta is None and hostlatam.es_autenticable()
    hostlatam.vincular_cuenta(IdentidadExterna("dev|contacto@hostlatam.co", "H", "contacto@hostlatam.co", True))
    usuarios.actualizar(hostlatam)
    por_cuenta = usuarios.buscar_por_identificador_externo("dev|contacto@hostlatam.co")
    assert isinstance(por_cuenta, Distribuidor) and por_cuenta.id == hostlatam.id
    assert por_cuenta.cuenta.identificador_externo == "dev|contacto@hostlatam.co"
    por_cuenta.cuenta.registrar_acceso()
    usuarios.actualizar(por_cuenta)
    assert usuarios.buscar_por_id(hostlatam.id).cuenta.ultimo_acceso is not None


def test_rf03_el_correo_del_cliente_se_actualiza_y_el_duplicado_es_error(usuarios, cliente, nuevo_cliente):
    cliente.correo = "laura.nueva@correo.co"
    usuarios.actualizar(cliente)
    assert usuarios.buscar_por_id(cliente.id).correo == "laura.nueva@correo.co"
    assert usuarios.buscar_por_correo("laura@correo.co") is None
    otro = nuevo_cliente(correo="otra@correo.co")
    usuarios.insertar(otro)
    otro.correo = "laura.mendez@gmail.com"  # el de un cliente de la semilla
    with pytest.raises(DuplicadoError) as e:
        usuarios.actualizar(otro)
    assert e.value.campo == "correo"


def test_buscar_por_identificador_correo_y_distribuidor(usuarios, cliente, distribuidor):
    assert usuarios.buscar_por_identificador_externo("dev|laura@correo.co").id == cliente.id
    assert usuarios.buscar_por_identificador_externo("no-existe") is None
    assert usuarios.buscar_por_correo(" LAURA@correo.co ").id == cliente.id
    assert usuarios.buscar_por_correo("nadie@x.co") is None
    assert usuarios.buscar_distribuidor_por_codigo("DIS-TEST01").id == distribuidor.id
    assert usuarios.buscar_distribuidor_por_codigo("DIS-NOEXIS") is None


def test_inactivar_es_baja_logica_y_oculta_al_distribuidor(usuarios, cliente, distribuidor):
    usuarios.inactivar(cliente.id)
    assert usuarios.buscar_por_id(cliente.id).activo is False
    usuarios.inactivar(distribuidor.id)
    assert usuarios.buscar_distribuidor_por_codigo("DIS-TEST01") is None
    with pytest.raises(NoEncontradoError):
        usuarios.inactivar(999999)


def test_busquedas_por_filtro_y_por_tipo(usuarios, cliente, distribuidor):
    assert {type(u).__name__ for u in usuarios.buscar_por_filtro("")} == {"Cliente", "Empleado", "Distribuidor"}
    assert len(usuarios.buscar_por_filtro("")) == 19 + 2  # la semilla (5 + 6 + 8) más el cliente y el distribuidor
    assert [c.id for c in usuarios.buscar_clientes("laura@correo")] == [cliente.id]
    assert usuarios.buscar_clientes("zzz") == []
    assert len(usuarios.buscar_empleados("")) == 6
    assert [e.documento for e in usuarios.buscar_empleados("1049632187")] == ["1049632187"]
    codigos = {d.codigo for d in usuarios.buscar_distribuidores("")}
    assert codigos == {"DIS-HLT01", "DIS-AND02", "DIS-CAR03", "DIS-QWP04", "DIS-LHG05", "DIS-TEST01"}
    assert [d.id for d in usuarios.buscar_distribuidores("DIS-TEST")] == [distribuidor.id]
    assert all(isinstance(u, Distribuidor) for u in usuarios.buscar_distribuidores("andina"))


def test_rf06_busqueda_por_documento_o_parte_del_nombre_sin_distinguir_mayusculas(usuarios):
    """La semilla de 02_datos.sql: el nombre se compara con ``lower(nombre)`` (índice idx_usuario_nombre)."""
    assert [d.nombre for d in usuarios.buscar_distribuidores("HOSTLATAM")] == ["Hostlatam S.A.S."]
    assert [d.nombre for d in usuarios.buscar_distribuidores("andina digital")] == ["Andina Digital Ltda."]
    assert [d.codigo for d in usuarios.buscar_distribuidores("901456782")] == ["DIS-HLT01"]  # por documento
    assert [d.documento for d in usuarios.buscar_distribuidores("1792456789001")] == ["1792456789001"]
    assert [c.nombre for c in usuarios.buscar_clientes("PANADERÍA")] == ["Panadería La Espiga S.A.S."]
    assert [c.id for c in usuarios.buscar_clientes("alarcón")] == [14]
    assert [c.id for c in usuarios.buscar_clientes("kofi")] == [18]
    assert usuarios.buscar_clientes("no existe") == []


def test_rf06_el_filtro_por_nombre_usa_lower_para_poder_apoyarse_en_el_indice(usuarios):
    from django.db import connection

    from chibchaweb.dominio.cuentas import Cliente
    from chibchaweb.persistencia.modelos_orm import UsuarioOrm

    consulta = type(usuarios)._filtrar(UsuarioOrm.objects.filter(tipo="CLIENTE"), "Laura")
    assert "LOWER(" in str(consulta.query).upper() and Cliente
    with connection.cursor() as cursor:
        cursor.execute("SELECT indexdef FROM pg_indexes WHERE indexname = 'idx_usuario_nombre'")
        assert "lower" in cursor.fetchone()[0]


def test_buscar_por_id_inexistente(usuarios):
    with pytest.raises(NoEncontradoError):
        usuarios.buscar_por_id(999999)


def test_correo_duplicado_lanza_duplicado_error(usuarios, cliente, nuevo_cliente):
    with pytest.raises(DuplicadoError) as e:
        usuarios.insertar(nuevo_cliente())
    assert e.value.campo == "correo"
