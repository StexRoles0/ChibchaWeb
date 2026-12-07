"""Un comando por tarea programada, contra PostgreSQL con adaptadores simulados."""

from datetime import date
from io import StringIO

from django.core.management import call_command

from chibchaweb.servicio.dto import DatosCuenta, DatosDistribuidor, DatosPago, DatosPerfil, DatosRegistro
from config.contenedor import contenedor


def _registrar(correo: str, codigo_distribuidor: str | None = None):
    perfil = DatosPerfil("Laura", correo, "300", "Calle 1 # 2-3", "Bogotá", "110111", correo.split("@")[0], "UNIX")
    pago = DatosPago("Carrera 7 # 1-1", "Bogotá", "110231", "4242424242424242", date(2099, 12, 1), "123", "VISA")
    registro = DatosRegistro(DatosCuenta(f"dev|{correo}", "Laura", correo), perfil, 2, 3, pago, codigo_distribuidor)
    resultado = contenedor().servicio_acceso.registrarse(registro)
    assert resultado.exito, resultado.mensaje
    return resultado.id_generado


def _correr(comando: str, fecha: str) -> str:
    salida = StringIO()
    call_command(comando, "--fecha", fecha, stdout=salida)
    return salida.getvalue()


def test_cargar_pagos_cobra_la_suscripcion_del_dia():
    id_cliente = _registrar("pagos@correo.co")
    salida = _correr("cargar_pagos", "2026-12-01")
    assert salida.startswith("cargar_pagos 2026-12-01: ") and "cobros procesados" in salida
    suscripcion = contenedor().usuarios.buscar_por_id(id_cliente).suscripciones[0]
    assert suscripcion.pagos[0].es_exitoso() and suscripcion.fecha_corte == date(2027, 6, 1)
    assert _correr("cargar_pagos", "2026-12-01").startswith("cargar_pagos 2026-12-01: 0 cobros")  # ya cobrada


def test_liquidar_comisiones_liquida_y_emite_el_cheque():
    servicio = contenedor().servicio_distribuidores
    id_dis = servicio.crear_distribuidor(DatosDistribuidor("Dora Dist", "NIT-1", "dora@correo.co", "300")).id_generado
    codigo = contenedor().usuarios.buscar_por_id(id_dis).codigo
    _registrar("referido@correo.co", codigo)
    _correr("cargar_pagos", "2026-12-01")
    salida = _correr("liquidar_comisiones", "2027-01-01")
    assert salida == "liquidar_comisiones 2027-01-01: 1 distribuidores liquidados\n"
    comision = contenedor().comisiones.buscar_por_filtro(codigo)[0]
    assert str(comision.cheque.monto) == "5.40" and comision.cheque.beneficiario == "Dora Dist"
    assert contenedor().usuarios.buscar_por_id(id_dis).fecha_proxima_liquidacion == date(2027, 2, 1)
    assert _correr("liquidar_comisiones", "2027-01-01").endswith("0 distribuidores liquidados\n")
