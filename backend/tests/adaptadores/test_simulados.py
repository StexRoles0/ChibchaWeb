"""Adaptadores simulados (D-05, D-06): mismas reglas que los reales, sin red."""

from datetime import date
from decimal import Decimal

import pytest

from chibchaweb.adaptadores.simulados import (
    PasarelaPagoSimulada,
    ProveedorAutenticacionSimulado,
    ValidadorMedioPagoSimulado,
)
from chibchaweb.dominio.cuentas import TarjetaCredito
from chibchaweb.dominio.errores import AutorizacionFallidaError, ValidacionError
from tests import falsos


def tarjeta(numero):
    return TarjetaCredito(numero, date(2030, 1, 1), falsos.franquicias_estandar()[0], "123")


def test_proveedor_dev_devuelve_identidad_verificada():
    identidad = ProveedorAutenticacionSimulado().autorizar("dev:laura.gomez@correo.co")
    assert identidad.identificador_externo == "dev|laura.gomez@correo.co"
    assert (
        identidad.correo == "laura.gomez@correo.co"
        and identidad.correo_verificado
        and identidad.nombre == "Laura Gomez"
    )


def test_proveedor_dev_noverificado_y_codigos_invalidos():
    assert not ProveedorAutenticacionSimulado().autorizar("dev-noverificado:a@b.co").correo_verificado
    for codigo in ("", "dev:", "otro:a@b.co", "sin-prefijo"):
        with pytest.raises(AutorizacionFallidaError):
            ProveedorAutenticacionSimulado().autorizar(codigo)


def test_validador_rechaza_tarjetas_que_terminan_en_0002():
    validador = ValidadorMedioPagoSimulado()
    assert validador.verificar(tarjeta("4242424242424242"))
    assert not validador.verificar(tarjeta("4000000000000002"))


def test_la_tarjeta_rechazada_por_el_validador_falla_con_validacion_error():
    with pytest.raises(ValidacionError) as e:
        tarjeta("4000000000000002").validar(ValidadorMedioPagoSimulado())
    assert e.value.campo == "numeroTarjeta"


def test_pasarela_rechaza_0341_y_devuelve_referencia_uuid8():
    pasarela = PasarelaPagoSimulada()
    assert pasarela.cobrar(tarjeta("4000000000000341"), Decimal("54.00")) == ""
    referencia = pasarela.cobrar(tarjeta("4242424242424242"), Decimal("54.00"))
    assert referencia.startswith("REF-") and len(referencia) == 12 and referencia[4:].isalnum()
    assert referencia != pasarela.cobrar(tarjeta("4242424242424242"), Decimal("54.00"))
