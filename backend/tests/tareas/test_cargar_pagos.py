"""RF-08 ``cargar_pagos [--fecha]`` (D-09): renovación con ``pr_registrar_renovacion`` y contingencia (RT04)."""

import logging
from datetime import UTC, date
from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection

from chibchaweb.dominio.errores import ContingenciaActivaError, ReglaNegocioError
from chibchaweb.dominio.facturacion import EstadoPago
from config.contenedor import contenedor


def correr(*args) -> str:
    salida = StringIO()
    call_command("cargar_pagos", *args, stdout=salida)
    return salida.getvalue()


def suscripcion(id):
    return contenedor().suscripciones.buscar_por_id(id)


def tarjeta_termina_en_0341(id_cliente):
    """Deja la tarjeta del cliente con un número que la pasarela simulada rechaza (D-06), cifrado con pgcrypto."""
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE tarjeta_credito SET numero_cifrado = encode(pgp_sym_encrypt('4000000000000341', %s, "
            "'cipher-algo=aes256'), 'base64') WHERE id = (SELECT id_medio_pago FROM cliente WHERE id = %s)",
            ["chibcha-demo-2026", id_cliente],
        )


def test_rf08_renueva_las_vencidas_de_la_semilla_y_cuenta_cada_resultado():
    """A 2026-11-20 vencen 7 suscripciones activas; la 3 es de la tarjeta vencida (cliente 14)."""
    assert correr("--fecha", "2026-11-20") == (
        "cargar_pagos 2026-11-20: 7 renovaciones procesadas (EXITOSO 6, FALLIDO 0, TARJETA_VENCIDA 1); 0 con error\n"
    )
    nuevos_cortes = {id: suscripcion(id).fecha_corte for id in (9, 1, 5, 2, 8, 4)}
    assert nuevos_cortes == {
        9: date(2026, 12, 3),  # Plata mensual
        1: date(2026, 12, 10),  # Oro mensual
        5: date(2026, 12, 12),
        2: date(2026, 12, 15),  # Platino mensual
        8: date(2026, 12, 18),
        4: date(2027, 2, 20),  # Oro trimestral: +3 meses
    }
    pagos = {id: suscripcion(id).pagos[-1] for id in nuevos_cortes}
    assert [str(pagos[id].monto) for id in (9, 1, 2, 4)] == ["5.00", "10.00", "20.00", "28.50"]  # RN-01
    assert all(p.estado is EstadoPago.EXITOSO and p.referencia_franquicia.startswith("REF-") for p in pagos.values())
    # la BD guarda la fecha de la corrida a medianoche (UTC)
    assert all(p.fecha.astimezone(UTC).date() == date(2026, 11, 20) for p in pagos.values())


def test_rf08_la_tarjeta_vencida_inactiva_la_suscripcion_sin_registrar_pago_ni_llamar_a_la_pasarela():
    antes = len(suscripcion(3).pagos)
    pasarela = contenedor().pasarela_pago
    with mock.patch.object(pasarela, "cobrar", wraps=pasarela.cobrar) as cobrar:
        assert "TARJETA_VENCIDA 1" in correr("--fecha", "2026-11-05")
    despues = suscripcion(3)
    assert despues.activa is False and len(despues.pagos) == antes and despues.fecha_corte == date(2026, 11, 5)
    llamadas = [c.args[0].numero[-4:] for c in cobrar.call_args_list]
    assert "5904" not in llamadas  # el número de la tarjeta vencida no llegó a la pasarela
    assert len(llamadas) == 1  # solo la suscripción 9, que también vencía (3 de noviembre)


def test_rf08_el_cobro_rechazado_deja_un_pago_fallido_y_la_suscripcion_inactiva():
    tarjeta_termina_en_0341(12)
    salida = correr("--fecha", "2026-11-10")
    assert "EXITOSO 1, FALLIDO 1, TARJETA_VENCIDA 1" in salida  # suscripciones 9, 1 y 3
    rechazada = suscripcion(1)
    assert rechazada.activa is False and rechazada.fecha_corte == date(2026, 11, 10)
    ultimo = rechazada.pagos[-1]
    assert (ultimo.estado, ultimo.referencia_franquicia, str(ultimo.monto)) == (EstadoPago.FALLIDO, None, "10.00")
    assert suscripcion(9).activa and suscripcion(9).fecha_corte == date(2026, 12, 3)


def test_rf08_correr_dos_veces_el_mismo_dia_no_renueva_dos_veces():
    correr("--fecha", "2026-11-20")
    assert "0 renovaciones procesadas" in correr("--fecha", "2026-11-20")
    assert len(suscripcion(9).pagos) == 3 + 1  # los 3 de la semilla (agosto, septiembre y octubre) y solo uno nuevo
    assert suscripcion(9).fecha_corte == date(2026, 12, 3)


def test_rf08_sin_vencidas_no_procesa_nada():
    assert "2026-11-02: 0 renovaciones procesadas" in correr("--fecha", "2026-11-02")


def test_rf08_sin_fecha_usa_hoy():
    from django.utils import timezone

    assert f"cargar_pagos {timezone.localdate().isoformat()}:" in correr()


def test_rf08_un_error_de_una_suscripcion_se_registra_con_su_id_y_el_lote_sigue(caplog):
    original = contenedor().suscripciones.registrar_renovacion

    def falla_la_9(id, referencia, fecha):
        if id == 9:
            raise ReglaNegocioError("La suscripción 9 no se puede renovar (4111111111111111)")
        return original(id, referencia, fecha)

    with (
        mock.patch.object(contenedor().suscripciones, "registrar_renovacion", side_effect=falla_la_9),
        caplog.at_level(logging.ERROR),
    ):
        salida = correr("--fecha", "2026-11-12")
    assert "EXITOSO 2, FALLIDO 0, TARJETA_VENCIDA 1); 1 con error" in salida  # 1 y 5 sí; la 3 vencida; la 9 falló
    assert suscripcion(9).fecha_corte == date(2026, 11, 3)
    assert suscripcion(1).fecha_corte == date(2026, 12, 10)
    assert "suscripción 9" in caplog.text and "4111" not in caplog.text  # solo el id, nunca datos de tarjeta


def test_rt04_la_contingencia_detiene_el_lote_con_un_error_del_comando():
    with (
        mock.patch.object(
            contenedor().suscripciones, "registrar_renovacion", side_effect=ContingenciaActivaError("BD caída")
        ),
        pytest.raises(CommandError, match="Contingencia activa"),
    ):
        correr("--fecha", "2026-11-20")


def test_rt04_con_eventos_pendientes_en_el_respaldo_no_corre():
    contenedor().gestor.respaldar("Usuario.actualizar", "{}")
    with pytest.raises(CommandError, match="eventos pendientes"):
        correr("--fecha", "2026-11-20")
    assert suscripcion(9).fecha_corte == date(2026, 11, 3)


def test_fecha_invalida_es_un_error_del_comando():
    with pytest.raises(CommandError, match="no es una fecha"):
        correr("--fecha", "ayer")
