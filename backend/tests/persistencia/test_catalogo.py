"""MapeadorCatalogo: lectura de los catálogos de database/02_datos.sql."""

from decimal import Decimal

import pytest

from chibchaweb.dominio.errores import NoEncontradoError


def test_paquetes_y_planes(catalogo):
    paquetes = catalogo.listar_paquetes()
    assert [(p.nombre, p.tarifa_mensual) for p in paquetes] == [
        ("Chibcha-Plata", Decimal("5.00")),
        ("Chibcha-Oro", Decimal("10.00")),
        ("Chibcha-Platino", Decimal("20.00")),
    ]
    assert catalogo.buscar_paquete(paquetes[1].id).nombre == "Chibcha-Oro"
    planes = catalogo.listar_planes()
    assert [(p.nombre, p.meses, p.descuento) for p in planes] == [
        ("Mensual", 1, Decimal("0.00")),
        ("Trimestral", 3, Decimal("0.05")),
        ("Semestral", 6, Decimal("0.10")),
        ("Anual", 12, Decimal("0.15")),
    ]
    assert catalogo.buscar_plan(planes[2].id).nombre == "Semestral"
    oro, semestral = catalogo.buscar_paquete(paquetes[1].id), catalogo.buscar_plan(planes[2].id)
    assert oro.calcular_monto(semestral) == Decimal("54.00")  # RN-01
    for consulta in (catalogo.buscar_paquete, catalogo.buscar_plan, catalogo.buscar_rol):
        with pytest.raises(NoEncontradoError):
            consulta(999999)


def test_franquicias(catalogo):
    assert [f.nombre for f in catalogo.listar_franquicias()] == ["VISA", "MASTERCARD", "DINERS"]
    visa = catalogo.buscar_franquicia("visa")
    assert visa.id and visa.reconoce_numero("4242424242424242") and not visa.reconoce_numero("5555555555554444")
    with pytest.raises(NoEncontradoError):
        catalogo.buscar_franquicia("AMEX")


def test_roles_con_operaciones(catalogo):
    roles = catalogo.listar_roles()
    assert [r.nombre for r in roles] == ["Administrador", "Gestión", "Soporte", "Facturación", "Comercial"]
    por_nombre = {r.nombre: set(r.operaciones) for r in roles}
    assert por_nombre == {
        "Administrador": {"GESTIONAR_EMPLEADOS", "GESTIONAR_DISTRIBUIDORES", "CONSULTAR_REGISTROS"},
        "Gestión": {"CALCULAR_COMISIONES", "REGISTRAR_CHEQUES", "CONSULTAR_REGISTROS"},
        "Soporte": {"ATENDER_TICKETS", "ESCALAR_TICKETS"},
        "Facturación": {"CONSULTAR_PAGOS"},
        "Comercial": {"CONSULTAR_CLIENTES", "CONSULTAR_REGISTROS"},
    }
    gestion = catalogo.buscar_rol(next(r.id for r in roles if r.nombre == "Gestión"))
    assert gestion.permite("CALCULAR_COMISIONES") and not gestion.permite("ATENDER_TICKETS")
    # nadie tiene MIGRAR_DATOS ni GESTIONAR_CONTINGENCIA: DOM y MIG quedaron fuera
    assert not any({"MIGRAR_DATOS", "GESTIONAR_CONTINGENCIA"} & ops for ops in por_nombre.values())


def test_niveles_de_servicio(catalogo):
    inicial = catalogo.buscar_nivel_inicial()
    assert (inicial.nombre, inicial.orden, inicial.es_ultimo) == ("Soporte", 1, False)
    segundo = catalogo.buscar_nivel_siguiente(inicial)
    assert (segundo.nombre, segundo.orden) == ("Gestión", 2)
    ultimo = catalogo.buscar_nivel_siguiente(segundo)
    assert (ultimo.nombre, ultimo.es_ultimo) == ("Desarrollo", True)
    assert catalogo.buscar_nivel_siguiente(ultimo) is None
