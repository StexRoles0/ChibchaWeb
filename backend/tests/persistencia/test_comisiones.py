"""MapeadorComision: comisión con pagos base y cheque, RF-09 (``pr_calcular_comisiones``), listados de RF-09/RF-10/RF-11
y RN-11 (el trigger asigna categoría y porcentaje). Datos de ``database/02_datos.sql``."""

from datetime import date, datetime
from decimal import Decimal

import pytest
from django.db import connection

from chibchaweb.dominio._comun import ZONA
from chibchaweb.dominio.errores import DuplicadoError, NoEncontradoError, ReglaNegocioError, ValidacionError
from chibchaweb.dominio.facturacion import Cheque, Comision, EstadoPago, Pago

PERIODO = (date(2026, 12, 1), date(2026, 12, 31))


@pytest.fixture
def escenario(usuarios, suscripciones, nuevo_cliente, distribuidor, nueva_suscripcion):
    """Un referido con una suscripción y dos pagos exitosos del periodo."""
    referido = nuevo_cliente(correo="ref@correo.co")
    referido.asociar_distribuidor(distribuidor)
    distribuidor.agregar_referido(referido)
    usuarios.insertar(referido)
    s = nueva_suscripcion(referido, "referido")
    fecha = datetime(2026, 12, 10, 9, 0, tzinfo=ZONA)
    for ref, monto in (("R1", "50.00"), ("R2", "30.00")):
        s.agregar_pago(Pago(Decimal(monto), EstadoPago.EXITOSO, s, fecha=fecha, referencia_franquicia=ref))
    suscripciones.insertar(s)
    return distribuidor, s


@pytest.fixture
def comision(escenario, suscripciones, comisiones):
    distribuidor, _ = escenario
    c = Comision(*PERIODO, 1, "BASICO", Decimal("0.10"), distribuidor)
    for pago in suscripciones.buscar_pagos_para_comision(distribuidor, *PERIODO):
        c.agregar_pago_base(pago)
    comisiones.insertar(c)
    return c


def test_ida_y_vuelta_y_marca_de_pagos(comisiones, comision, suscripciones, escenario):
    distribuidor, s = escenario
    assert comision.id and comision.calcular_monto() == Decimal("8.00")
    leida = comisiones.buscar_por_id(comision.id)
    assert (
        leida is not comision and leida.beneficiario.id == distribuidor.id and leida.beneficiario.codigo == "DIS-TEST01"
    )
    assert (leida.fecha_inicio, leida.fecha_fin, leida.clientes_referidos) == (*PERIODO, 1)
    assert (leida.nombre_categoria, leida.porcentaje) == ("BASICO", Decimal("0.10"))  # lo fija el trigger RN-11
    assert sorted(p.monto for p in leida.pagos_base) == [Decimal("30.00"), Decimal("50.00")]
    assert all(p.comisionado for p in leida.pagos_base) and leida.calcular_monto() == Decimal("8.00")
    assert leida.cheque is None and not leida.tiene_cheque()
    assert suscripciones.buscar_pagos_para_comision(distribuidor, *PERIODO) == []  # ya comisionados
    with connection.cursor() as c:
        c.execute("SELECT count(*) FROM pago WHERE id_comision=%s", [comision.id])
        assert c.fetchone()[0] == 2


def test_registrar_cheque_y_recargar(comisiones, comision):
    comision.asociar_cheque(Cheque("CHQ-2026-000001", "Andes Digital 2", Decimal("8.00"), date(2027, 1, 1)))
    comisiones.registrar_cheque(comision)
    comisiones.registrar_cheque(comision)  # idempotente
    assert comision.cheque.id
    leida = comisiones.buscar_por_id(comision.id)
    assert leida.tiene_cheque()
    assert (leida.cheque.numero, leida.cheque.beneficiario, leida.cheque.monto, leida.cheque.fecha_emision) == (
        "CHQ-2026-000001",
        "Andes Digital 2",
        Decimal("8.00"),
        date(2027, 1, 1),
    )
    assert leida.cheque.monto_en_letras() == "OCHO DÓLARES CON 00/100"


def test_cheque_duplicado_y_sin_cheque(comisiones, comision, escenario, suscripciones):
    with pytest.raises(ValidacionError):
        comisiones.registrar_cheque(comision)
    comision.asociar_cheque(Cheque("CHQ-2026-000002", "Andes Digital 2", Decimal("8.00"), date(2027, 1, 1)))
    comisiones.registrar_cheque(comision)
    # El trigger RN-18 (D-39) valida fecha, monto y beneficiario antes que el UNIQUE del número, así que el cheque
    # repetido es válido en todo lo demás: comisión de noviembre con un pago de 20.00 (10 % = 2.00).
    _, s = escenario
    noviembre = Pago(
        Decimal("20.00"),
        EstadoPago.EXITOSO,
        s,
        fecha=datetime(2026, 11, 10, 9, 0, tzinfo=ZONA),
        referencia_franquicia="R3",
    )
    s.agregar_pago(noviembre)
    suscripciones.registrar_pago(noviembre)
    otro_periodo = (date(2026, 11, 1), date(2026, 11, 30))
    otra = Comision(*otro_periodo, 1, "BASICO", Decimal("0.10"), comision.beneficiario)
    for pago in suscripciones.buscar_pagos_para_comision(comision.beneficiario, *otro_periodo):
        otra.agregar_pago_base(pago)
    otra.asociar_cheque(Cheque("CHQ-2026-000002", "Andes Digital 2", Decimal("2.00"), date(2027, 1, 1)))
    with pytest.raises(DuplicadoError) as e:
        comisiones.insertar(otra)
    assert e.value.campo == "numero"


def test_insertar_con_cheque_y_actualizar(comisiones, escenario, suscripciones):
    distribuidor, s = escenario
    c = Comision(*PERIODO, 1, "BASICO", Decimal("0.10"), distribuidor)
    for pago in suscripciones.buscar_pagos_para_comision(distribuidor, *PERIODO)[:1]:
        c.agregar_pago_base(pago)
    c.asociar_cheque(Cheque("CHQ-2026-000009", "Andes Digital 2", c.calcular_monto(), date(2027, 1, 2)))
    comisiones.insertar(c)
    assert c.cheque.id and comisiones.buscar_por_id(c.id).cheque.numero == "CHQ-2026-000009"
    segundo = suscripciones.buscar_pagos_para_comision(distribuidor, *PERIODO)
    assert len(segundo) == 1
    c.agregar_pago_base(segundo[0])
    comisiones.actualizar(c)  # marca el segundo pago
    assert len(comisiones.buscar_por_id(c.id).pagos_base) == 2
    assert suscripciones.buscar_pagos_para_comision(distribuidor, *PERIODO) == []


def test_buscar_por_filtro_y_no_encontrada(comisiones, comision):
    assert [c.id for c in comisiones.buscar_por_filtro("andes digital 2")] == [comision.id]
    assert [c.id for c in comisiones.buscar_por_filtro("DIS-TEST")] == [comision.id]
    assert [c.id for c in comisiones.buscar_por_filtro("PREMIUM")] == []
    assert comision.id in [c.id for c in comisiones.buscar_por_filtro("basico")]
    assert comisiones.buscar_por_filtro("zzz") == []
    with pytest.raises(NoEncontradoError):
        comisiones.buscar_por_id(999999)


def test_actualizar_con_cheque_sin_id_falla_en_vez_de_descartarlo(comisiones, comision):
    comision.asociar_cheque(Cheque("CHQ-2026-000003", "Andes Digital 2", Decimal("8.00"), date(2027, 1, 1)))
    with pytest.raises(RuntimeError, match="registrar_cheque"):
        comisiones.actualizar(comision)
    comisiones.registrar_cheque(comision)
    comisiones.actualizar(comision)  # con el cheque ya escrito, actualizar funciona


# --- RF-09 pr_calcular_comisiones sobre la semilla ------------------------------------------------
OCTUBRE = date(2026, 10, 1)


def _fila(sql, params=None):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def test_rf09_la_semilla_trae_siete_comisiones_liquidadas_con_su_base_y_monto(comisiones):
    todas = comisiones.listar_por_mes(None)
    assert [(c.mes, c.beneficiario.nombre) for c in todas] == [
        ("2026-09", "Andina Digital Ltda."),
        ("2026-09", "Hostlatam S.A.S."),
        ("2026-09", "Lima Hosting Group S.A.C."),
        ("2026-08", "Andina Digital Ltda."),
        ("2026-08", "Hostlatam S.A.S."),
        ("2026-08", "Lima Hosting Group S.A.C."),
        ("2026-04", "Quito Web Partners"),
    ]
    septiembre = {c.beneficiario.codigo: c for c in comisiones.listar_por_mes(date(2026, 9, 1))}
    hostlatam = septiembre["DIS-HLT01"]
    assert (hostlatam.base, hostlatam.calcular_monto(), hostlatam.nombre_categoria) == (
        Decimal("35.00"),
        Decimal("3.50"),
        "BASICO",
    )
    assert hostlatam.cheque.numero == "CHQ-2026-0132" and hostlatam.cheque.monto == Decimal("3.50")
    assert hostlatam.tiene_cheque() and septiembre["DIS-AND02"].calcular_monto() == Decimal("1.50")
    abril = comisiones.listar_por_mes(date(2026, 4, 1))[0]
    assert (abril.base, abril.calcular_monto()) == (Decimal("108.00"), Decimal("10.80"))  # CHQ-2026-0041: 4 dígitos
    assert comisiones.listar_por_mes(date(2026, 7, 1)) == []


def test_rf11_las_comisiones_de_un_distribuidor_van_por_mes_descendente(comisiones):
    hostlatam = [c for c in comisiones.listar_por_mes(None) if c.beneficiario.codigo == "DIS-HLT01"]
    suyas = comisiones.listar_por_distribuidor(hostlatam[0].beneficiario.id)
    assert [c.mes for c in suyas] == ["2026-09", "2026-08"]
    assert all(c.beneficiario.codigo == "DIS-HLT01" for c in suyas)
    assert comisiones.listar_por_distribuidor(3) == []  # Redes del Caribe no tiene comisiones


def test_rf09_calcular_octubre_liquida_cuatro_distribuidores_y_marca_los_pagos(comisiones):
    assert [c for c in comisiones.listar_por_mes(OCTUBRE)] == []
    assert comisiones.calcular_mes(OCTUBRE) == 4
    octubre = {c.beneficiario.codigo: c for c in comisiones.listar_por_mes(OCTUBRE)}
    assert set(octubre) == {"DIS-HLT01", "DIS-AND02", "DIS-QWP04", "DIS-LHG05"}  # Redes del Caribe no tiene referidos
    assert [
        (c.base, c.calcular_monto(), c.clientes_referidos) for c in (octubre["DIS-HLT01"], octubre["DIS-QWP04"])
    ] == [
        (Decimal("35.00"), Decimal("3.50"), 2),
        (Decimal("108.00"), Decimal("10.80"), 1),
    ]
    assert all(c.nombre_categoria == "BASICO" and c.porcentaje == Decimal("0.10") for c in octubre.values())
    assert not any(c.tiene_cheque() for c in octubre.values())
    # 6 pagos de octubre quedan comisionados; solo queda libre el de un cliente sin distribuidor (suscripción 3)
    assert _fila("SELECT count(*) FROM pago WHERE id_comision = %s", [octubre["DIS-HLT01"].id]) == [(3,)]
    assert _fila(
        "SELECT id_suscripcion FROM pago WHERE estado='EXITOSO' AND NOT comisionado AND fecha >= %s", [OCTUBRE]
    ) == [(3,)]


def test_rf09_un_mes_ya_calculado_es_regla_de_negocio_con_el_mensaje_de_la_bd(comisiones):
    comisiones.calcular_mes(OCTUBRE)
    with pytest.raises(ReglaNegocioError, match="Las comisiones de 2026-10 ya fueron calculadas"):
        comisiones.calcular_mes(OCTUBRE)
    with pytest.raises(ReglaNegocioError, match="Las comisiones de 2026-09 ya fueron calculadas"):
        comisiones.calcular_mes(date(2026, 9, 1))


def test_rf09_un_mes_que_no_ha_terminado_es_regla_de_negocio(comisiones):
    (hoy,) = _fila("SELECT current_date")[0]
    with pytest.raises(ReglaNegocioError, match="aún no ha terminado"):
        comisiones.calcular_mes(hoy.replace(day=1))


def test_rf09_el_mes_debe_ser_el_primer_dia(comisiones):
    with pytest.raises(ReglaNegocioError, match="primer día"):
        comisiones.calcular_mes(date(2026, 10, 15))


def test_rn11_con_mas_de_100_suscripciones_activas_el_trigger_asigna_premium_al_15_por_ciento(comisiones):
    """RN-11: la categoría la decide el trigger de la BD, no Python. Se agregan 99 sitios al cliente 12 de Hostlatam
    (que ya tenía 3 suscripciones activas entre sus referidos): 102 activas, más de 100."""
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO sitio_web (subdominio, plataforma) SELECT 'masivo' || n || '.chibchaweb.co', 'UNIX' "
            "FROM generate_series(1, 99) n"
        )
        cursor.execute(
            "INSERT INTO suscripcion (id_titular, id_sitio, id_paquete, id_plan, fecha_inicio, fecha_corte) "
            "SELECT 12, s.id, 1, 1, '2026-10-01', '2026-11-01' FROM sitio_web s WHERE s.subdominio LIKE 'masivo%'"
        )
    comisiones.calcular_mes(OCTUBRE)
    octubre = {c.beneficiario.codigo: c for c in comisiones.listar_por_mes(OCTUBRE)}
    premium, basico = octubre["DIS-HLT01"], octubre["DIS-QWP04"]
    assert (premium.nombre_categoria, premium.porcentaje, premium.calcular_monto()) == (
        "PREMIUM",
        Decimal("0.15"),
        Decimal("5.25"),  # 35.00 × 0.15
    )
    assert (basico.nombre_categoria, basico.porcentaje) == ("BASICO", Decimal("0.10"))


def test_rf10_registrar_un_cheque_de_una_comision_de_la_semilla(comisiones):
    pendiente = comisiones.calcular_mes(OCTUBRE) and comisiones.listar_por_mes(OCTUBRE)[0]
    cargada = comisiones.buscar_por_id(pendiente.id)
    cheque = cargada.emitir_cheque("CHQ-OCT-001", date(2026, 11, 3))
    comisiones.registrar_cheque(cargada)
    assert cheque.id and cheque.beneficiario == cargada.beneficiario.nombre
    leida = [c for c in comisiones.listar_por_mes(OCTUBRE) if c.id == pendiente.id][0]
    assert leida.tiene_cheque() and leida.cheque.numero == "CHQ-OCT-001"
    otra = comisiones.buscar_por_id(comisiones.listar_por_mes(OCTUBRE)[1].id)
    otra.emitir_cheque("CHQ-2026-0132", date(2026, 11, 3))  # ya existe en la semilla
    with pytest.raises(DuplicadoError) as e:
        comisiones.registrar_cheque(otra)
    assert e.value.campo == "numero"
