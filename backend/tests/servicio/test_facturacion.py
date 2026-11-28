"""RF-08 cargar_pagos: renovación de las suscripciones vencidas con ``pr_registrar_renovacion`` (repositorios en
memoria: el procedimiento solo se anota; sus reglas se prueban contra PostgreSQL en tests/tareas)."""

from datetime import date

import pytest

from chibchaweb.dominio.errores import ContingenciaActivaError
from chibchaweb.dominio.facturacion import ResultadoRenovacion
from chibchaweb.servicio.dto import ResultadoCargaDTO

HOY = date(2026, 12, 1)


def test_rf08_pide_la_referencia_y_llama_al_procedimiento_una_vez_por_suscripcion(
    facturacion, suscripciones, pasarela, nuevo_cliente_con_suscripcion
):
    s = nuevo_cliente_con_suscripcion(corte=HOY)  # Oro Semestral, 54.00
    r = facturacion.cargar_pago(HOY)
    assert r == ResultadoCargaDTO(exitosos=1) and r.procesados == 1
    ((id_suscripcion, referencia, fecha),) = suscripciones.renovaciones
    assert (id_suscripcion, fecha) == (s.id, HOY) and referencia.startswith("REF-")
    assert pasarela.cobros[0][1] == 54


def test_rf08_solo_se_renuevan_las_vencidas_y_activas(facturacion, suscripciones, nuevo_cliente_con_suscripcion):
    vencida = nuevo_cliente_con_suscripcion("a@correo.co", corte=date(2026, 11, 30))
    de_hoy = nuevo_cliente_con_suscripcion("b@correo.co", corte=HOY)  # fechaCorte ≤ fecha: vencida
    futura = nuevo_cliente_con_suscripcion("c@correo.co", corte=date(2026, 12, 2))
    inactiva = nuevo_cliente_con_suscripcion("d@correo.co", corte=HOY)
    inactiva.suspender()
    assert facturacion.cargar_pago(HOY).procesados == 2
    assert {r[0] for r in suscripciones.renovaciones} == {vencida.id, de_hoy.id}
    assert futura.id not in {r[0] for r in suscripciones.renovaciones}


def test_rf08_el_servicio_vuelve_a_comprobar_la_vencida_y_la_activa(
    facturacion, suscripciones, nuevo_cliente_con_suscripcion, monkeypatch
):
    """Aunque el repositorio devuelva de más, no se renueva lo que no está vencido ni lo suspendido."""
    futura = nuevo_cliente_con_suscripcion("c@correo.co", corte=date(2026, 12, 2))
    suspendida = nuevo_cliente_con_suscripcion("d@correo.co", corte=HOY)
    suspendida.suspender()
    monkeypatch.setattr(suscripciones, "buscar_vencidas", lambda fecha: [futura, suspendida])
    assert facturacion.cargar_pago(HOY) == ResultadoCargaDTO()
    assert not suscripciones.renovaciones


def test_rf08_tarjeta_rechazada_por_la_pasarela_pasa_referencia_nula_y_el_lote_sigue(
    facturacion, suscripciones, nuevo_cliente_con_suscripcion
):
    mala = nuevo_cliente_con_suscripcion("mala@correo.co", numero="4111111111110341", corte=HOY)  # termina en 0341
    buena = nuevo_cliente_con_suscripcion("buena@correo.co", corte=HOY)
    r = facturacion.cargar_pago(HOY)
    assert (r.exitosos, r.fallidos, r.tarjetas_vencidas, r.errores) == (1, 1, 0, 0)
    referencias = {id: ref for id, ref, _ in suscripciones.renovaciones}
    assert referencias[mala.id] is None and referencias[buena.id] is not None


def test_rf08_falla_de_la_pasarela_pasa_referencia_nula(
    facturacion, pasarela, suscripciones, nuevo_cliente_con_suscripcion, monkeypatch
):
    nuevo_cliente_con_suscripcion(corte=HOY)

    def caida(medio, monto):
        raise ConnectionError("sin red")

    monkeypatch.setattr(pasarela, "cobrar", caida)
    assert facturacion.cargar_pago(HOY).fallidos == 1
    assert suscripciones.renovaciones[0][1] is None


def test_rf08_tarjeta_vencida_no_llama_a_la_pasarela_y_cuenta_tarjeta_vencida(
    facturacion, pasarela, suscripciones, nuevo_cliente_con_suscripcion
):
    s = nuevo_cliente_con_suscripcion(vencimiento=date(2026, 11, 30), corte=HOY)
    suscripciones.resultados_renovacion[s.id] = ResultadoRenovacion.TARJETA_VENCIDA  # lo que decide la BD
    r = facturacion.cargar_pago(HOY)
    assert (r.tarjetas_vencidas, r.exitosos, r.fallidos) == (1, 0, 0)
    assert not pasarela.cobros and suscripciones.renovaciones == [(s.id, None, HOY)]


def test_rf08_cuenta_cada_resultado_que_devuelve_la_bd(facturacion, suscripciones, nuevo_cliente_con_suscripcion):
    a, b, c, d = (nuevo_cliente_con_suscripcion(f"{n}@correo.co", corte=HOY) for n in "abcd")
    suscripciones.resultados_renovacion |= {
        b.id: ResultadoRenovacion.FALLIDO,
        c.id: ResultadoRenovacion.TARJETA_VENCIDA,
        d.id: ResultadoRenovacion.EXITOSO,
    }
    r = facturacion.cargar_pago(HOY)
    assert (r.exitosos, r.fallidos, r.tarjetas_vencidas, r.errores, r.procesados) == (2, 1, 1, 0, 4)


def test_sin_vencidas_no_procesa_nada(facturacion, nuevo_cliente_con_suscripcion):
    nuevo_cliente_con_suscripcion(corte=date(2027, 1, 1))
    assert facturacion.cargar_pago(HOY) == ResultadoCargaDTO()


def test_rf08_un_error_de_una_suscripcion_se_registra_y_el_lote_continua(
    facturacion, suscripciones, nuevo_cliente_con_suscripcion, caplog
):
    mala = nuevo_cliente_con_suscripcion("mala@correo.co", corte=HOY)
    buena = nuevo_cliente_con_suscripcion("buena@correo.co", corte=HOY)
    suscripciones.renovaciones_con_error.add(mala.id)
    with caplog.at_level("ERROR"):
        r = facturacion.cargar_pago(HOY)
    assert (r.exitosos, r.errores) == (1, 1)
    assert [x[0] for x in suscripciones.renovaciones] == [buena.id]
    # solo el id de la suscripción: ni el mensaje de la BD ni datos de tarjeta
    assert caplog.messages == [f"No se pudo renovar la suscripción {mala.id}"]
    assert all(rec.exc_info is None for rec in caplog.records)


def test_contingencia_detiene_el_lote_e_informa_cuantas_alcanzo(
    facturacion, suscripciones, nuevo_cliente_con_suscripcion, monkeypatch
):
    primera = nuevo_cliente_con_suscripcion("a@correo.co", corte=HOY)
    segunda = nuevo_cliente_con_suscripcion("b@correo.co", corte=HOY)
    nuevo_cliente_con_suscripcion("c@correo.co", corte=HOY)
    original = suscripciones.registrar_renovacion

    def cae_en_la_segunda(id_suscripcion, referencia, fecha):
        if id_suscripcion == segunda.id:
            raise ContingenciaActivaError("La base de datos no está disponible.")
        return original(id_suscripcion, referencia, fecha)

    monkeypatch.setattr(suscripciones, "registrar_renovacion", cae_en_la_segunda)
    with pytest.raises(ContingenciaActivaError, match="tras 1 renovaciones procesadas"):
        facturacion.cargar_pago(HOY)
    assert [r[0] for r in suscripciones.renovaciones] == [primera.id]
