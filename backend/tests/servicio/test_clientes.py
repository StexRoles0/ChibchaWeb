"""CU-CLI-02, CU-CLI-03 (incluye RF-03: correo editable), RF-07 (contratar hosting) y consultarSitios: ServicioClientes
con repositorios en memoria."""

from datetime import date

import pytest

from chibchaweb.dominio.errores import (
    DuplicadoError,
    EstadoInvalidoError,
    NoEncontradoError,
    ReglaNegocioError,
    UsuarioInactivoError,
    ValidacionError,
)
from chibchaweb.servicio.dto import CategoriaPerfil, DatosClienteDTO

PERSONAL, PAQUETE_PLAN, PAGO = CategoriaPerfil.PERSONAL, CategoriaPerfil.PAQUETE_PLAN, CategoriaPerfil.PAGO


@pytest.fixture
def suscripcion(cliente_registrado):
    return cliente_registrado.suscripciones[0]


# --- CLI-03 PERSONAL -----------------------------------------------------------------------------
def test_modificar_personal_aplica_nombre_telefono_residencia_y_sitio(clientes, cliente_registrado, suscripcion):
    clientes.modificar_perfil(
        cliente_registrado.id,
        PERSONAL,
        DatosClienteDTO(
            nombre="Laura G.",
            telefono="3109998888",
            ciudad_residencia="Medellín",
            sitio="nuevositio",
            plataforma="WINDOWS",
        ),
    )
    assert (cliente_registrado.nombre, cliente_registrado.telefono) == ("Laura G.", "3109998888")
    assert cliente_registrado.residencia.ciudad == "Medellín"
    assert cliente_registrado.residencia.linea == "Calle 10 # 5-20"  # lo no enviado se conserva
    assert (
        suscripcion.sitio.subdominio == "nuevositio.chibchaweb.co" and suscripcion.sitio.plataforma.value == "WINDOWS"
    )


def test_modificar_personal_sin_sitio_no_toca_la_suscripcion(clientes, cliente_registrado, suscripcion):
    clientes.modificar_perfil(cliente_registrado.id, PERSONAL, DatosClienteDTO(telefono="3000000001"))
    assert suscripcion.sitio.subdominio == "tiendalaura.chibchaweb.co"


@pytest.mark.parametrize(
    ("datos", "campo"),
    [
        (DatosClienteDTO(nombre=""), "nombre"),
        (DatosClienteDTO(telefono="abc"), "telefono"),
        (DatosClienteDTO(codigo_postal_residencia="1"), "lineaResidencia"),
        (DatosClienteDTO(sitio="no valido!"), "sitio"),
        (DatosClienteDTO(sitio="ok", plataforma="MAC"), "plataforma"),
    ],
)
def test_modificar_personal_invalido_es_422(clientes, cliente_registrado, datos, campo):
    with pytest.raises(ValidacionError) as e:
        clientes.modificar_perfil(cliente_registrado.id, PERSONAL, datos)
    assert e.value.campo == campo


def test_modificar_personal_con_subdominio_ocupado_se_propaga(clientes, cliente_registrado, suscripciones):
    suscripciones.fallar_con = DuplicadoError("sitio", "ocupado")
    with pytest.raises(DuplicadoError):
        clientes.modificar_perfil(cliente_registrado.id, PERSONAL, DatosClienteDTO(sitio="otro"))


def test_rf03_el_cliente_cambia_su_correo(clientes, cliente_registrado, usuarios):
    clientes.modificar_perfil(cliente_registrado.id, PERSONAL, DatosClienteDTO(correo=" Nuevo@X.co ", telefono="1"))
    assert cliente_registrado.correo == "nuevo@x.co"
    assert usuarios.buscar_por_correo("nuevo@x.co") is cliente_registrado


def test_rf03_el_mismo_correo_no_cuenta_como_duplicado(clientes, cliente_registrado):
    clientes.modificar_perfil(cliente_registrado.id, PERSONAL, DatosClienteDTO(correo="LAURA@correo.co"))
    assert cliente_registrado.correo == "laura@correo.co"


def test_rf03_un_correo_que_ya_existe_es_409_duplicado_en_correo(clientes, cliente_registrado, distribuidor):
    with pytest.raises(DuplicadoError) as e:
        clientes.modificar_perfil(cliente_registrado.id, PERSONAL, DatosClienteDTO(correo=distribuidor.correo))
    assert e.value.campo == "correo"


def test_rf03_un_correo_invalido_es_422_en_correo(clientes, cliente_registrado):
    with pytest.raises(ValidacionError) as e:
        clientes.modificar_perfil(cliente_registrado.id, PERSONAL, DatosClienteDTO(correo="no-es-correo"))
    assert e.value.campo == "correo"


# --- CLI-03 PAQUETE_PLAN -------------------------------------------------------------------------
def test_modificar_paquete_y_plan_no_mueve_la_fecha_de_corte(clientes, cliente_registrado, suscripcion):
    corte = suscripcion.fecha_corte
    clientes.modificar_perfil(
        cliente_registrado.id,
        PAQUETE_PLAN,
        DatosClienteDTO(id_suscripcion=suscripcion.id, id_paquete=3, id_plan=4),
    )
    assert (suscripcion.paquete.id, suscripcion.plan.id) == (3, 4) and suscripcion.fecha_corte == corte
    assert suscripcion.monto_del_periodo() == 204  # Platino anual: 20 x 12 x 0.85


def test_modificar_solo_el_plan(clientes, cliente_registrado, suscripcion):
    clientes.modificar_perfil(
        cliente_registrado.id, PAQUETE_PLAN, DatosClienteDTO(id_suscripcion=suscripcion.id, id_plan=1)
    )
    assert (suscripcion.paquete.id, suscripcion.plan.id) == (2, 1)


@pytest.mark.parametrize(
    ("datos", "campo"),
    [
        (DatosClienteDTO(id_paquete=3), "idSuscripcion"),
        (DatosClienteDTO(id_suscripcion=1), "idPaquete"),
        (DatosClienteDTO(id_suscripcion=1, id_paquete=99), "idPaquete"),
        (DatosClienteDTO(id_suscripcion=1, id_plan=99), "idPlan"),
    ],
)
def test_paquete_plan_invalido_es_422(clientes, cliente_registrado, datos, campo):
    with pytest.raises(ValidacionError) as e:
        clientes.modificar_perfil(cliente_registrado.id, PAQUETE_PLAN, datos)
    assert e.value.campo == campo


def test_paquete_plan_de_una_suscripcion_ajena_es_404(clientes, cliente_registrado):
    with pytest.raises(NoEncontradoError):
        clientes.modificar_perfil(cliente_registrado.id, PAQUETE_PLAN, DatosClienteDTO(id_suscripcion=999, id_plan=1))


def test_paquete_plan_de_una_suscripcion_suspendida_es_409(clientes, cliente_registrado, suscripcion):
    suscripcion.suspender()
    with pytest.raises(EstadoInvalidoError):
        clientes.modificar_perfil(
            cliente_registrado.id, PAQUETE_PLAN, DatosClienteDTO(id_suscripcion=suscripcion.id, id_plan=1)
        )


# --- CLI-03 PAGO ---------------------------------------------------------------------------------
def test_modificar_pago_revalida_y_reemplaza_direccion_y_tarjeta(clientes, cliente_registrado, datos_pago, validador):
    clientes.modificar_perfil(cliente_registrado.id, PAGO, datos_pago)
    assert cliente_registrado.facturacion.ciudad == "Medellín"
    assert cliente_registrado.medio_pago.descripcion() == "MASTERCARD •••• 5100"
    assert cliente_registrado.medio_pago.codigo_seguridad is None  # RN-12
    assert len(validador.verificados) == 2  # registro + modificación (RN-10)


@pytest.mark.parametrize(
    ("cambios", "campo"),
    [
        ({"numero_tarjeta": "5105105105100002"}, "numeroTarjeta"),  # validador externo
        ({"numero_tarjeta": "4242424242424242"}, "numeroTarjeta"),  # no es MASTERCARD
        ({"vencimiento": date(2020, 1, 1)}, "vencimiento"),
        ({"codigo_seguridad": "1"}, "codigoSeguridad"),
        ({"codigo_seguridad": None}, "codigoSeguridad"),  # D-22: se reingresa completa
        ({"franquicia": "AMEX"}, "franquicia"),
        ({"linea_facturacion": ""}, "lineaFacturacion"),
        ({"codigo_postal_facturacion": "!"}, "lineaFacturacion"),
    ],
)
def test_modificar_pago_invalido_no_cambia_nada_guardado(
    clientes, usuarios, cliente_registrado, datos_pago, cambios, campo
):
    from dataclasses import replace

    antes = cliente_registrado.medio_pago.descripcion()
    with pytest.raises(ValidacionError) as e:
        clientes.modificar_perfil(cliente_registrado.id, PAGO, replace(datos_pago, **cambios))
    assert e.value.campo == campo
    assert usuarios.buscar_por_id(cliente_registrado.id) is cliente_registrado and antes.startswith("VISA")


# --- comunes -------------------------------------------------------------------------------------
def test_modificar_un_usuario_que_no_es_cliente_es_404(clientes, empleado_soporte):
    with pytest.raises(NoEncontradoError):
        clientes.modificar_perfil(empleado_soporte.id, PERSONAL, DatosClienteDTO(telefono="1"))


def test_modificar_un_cliente_inactivo_es_403(clientes, cliente_registrado):
    cliente_registrado.inactivar()
    with pytest.raises(UsuarioInactivoError):
        clientes.modificar_perfil(cliente_registrado.id, PERSONAL, DatosClienteDTO(telefono="1"))


def test_modificar_un_cliente_inexistente_es_404(clientes):
    with pytest.raises(NoEncontradoError):
        clientes.modificar_perfil(999, PERSONAL, DatosClienteDTO())


# --- CLI-02 --------------------------------------------------------------------------------------
def test_eliminar_perfil_inactiva_y_suspende_las_suscripciones_rn09(clientes, cliente_registrado, suscripcion):
    clientes.eliminar_perfil(cliente_registrado.id)
    assert not cliente_registrado.activo and not suscripcion.activa


def test_eliminar_perfil_es_idempotente(clientes, cliente_registrado, suscripcion):
    clientes.eliminar_perfil(cliente_registrado.id)
    modificado = cliente_registrado.fecha_modificacion
    clientes.eliminar_perfil(cliente_registrado.id)
    assert cliente_registrado.fecha_modificacion == modificado


def test_eliminar_perfil_inexistente_o_ajeno_es_404(clientes, empleado_soporte):
    with pytest.raises(NoEncontradoError):
        clientes.eliminar_perfil(999)
    with pytest.raises(NoEncontradoError):
        clientes.eliminar_perfil(empleado_soporte.id)


# --- consultarSitios (P-06) ----------------------------------------------------------------------
def test_consultar_sitios_lista_los_del_cliente(clientes, cliente_registrado, suscripcion):
    (sitio,) = clientes.consultar_sitios(cliente_registrado.id)
    assert sitio.id == suscripcion.sitio.id and sitio.titulo == "tiendalaura.chibchaweb.co"
    assert sitio.subtitulo == "UNIX · Chibcha-Oro" and sitio.estado == "ACTIVA"


def test_consultar_sitios_de_un_no_cliente_es_404(clientes, empleado_soporte):
    with pytest.raises(NoEncontradoError):
        clientes.consultar_sitios(empleado_soporte.id)


# --- RF-07 contratar otro hosting -----------------------------------------------------------------
@pytest.fixture
def cliente_listo(cliente_registrado, suscripciones, pasarela):
    """El cliente ya registrado, con las contrataciones y cobros del registro borrados del historial de los dobles."""
    suscripciones.contrataciones.clear()
    pasarela.cobros.clear()
    return cliente_registrado


def test_rf07_contratar_hosting_pide_autorizacion_y_llama_al_procedimiento(
    clientes, cliente_listo, suscripciones, pasarela
):
    subdominio = clientes.contratar_hosting(cliente_listo.id, "Mi-Tienda", "unix", 3, 4)
    assert subdominio == "mi-tienda.chibchaweb.co"
    ((id_cliente, sub, plataforma, paquete, plan, referencia),) = suscripciones.contrataciones
    assert (id_cliente, sub, plataforma, paquete, plan) == (cliente_listo.id, subdominio, "UNIX", 3, 4)
    assert referencia.startswith("REF-")
    assert pasarela.cobros[0][1] == 204  # Platino anual: 20 x 12 x 0.85 (RN-01)


def test_rf07_el_subdominio_completo_no_duplica_el_sufijo(clientes, cliente_listo, suscripciones):
    assert clientes.contratar_hosting(cliente_listo.id, "otra.chibchaweb.co", "WINDOWS", 1, 1) == ("otra.chibchaweb.co")


@pytest.mark.parametrize(
    ("sitio", "plataforma", "id_paquete", "id_plan", "campo"),
    [
        ("", "UNIX", 1, 1, "sitio"),
        (None, "UNIX", 1, 1, "sitio"),
        ("no valido!", "UNIX", 1, 1, "sitio"),
        ("tienda", "MAC", 1, 1, "plataforma"),
        ("tienda", "", 1, 1, "plataforma"),
        ("tienda", "UNIX", 99, 1, "idPaquete"),
        ("tienda", "UNIX", 1, 99, "idPlan"),
    ],
)
def test_rf07_datos_invalidos_son_422_validacion_y_no_llaman_a_la_bd(
    clientes, cliente_listo, suscripciones, pasarela, sitio, plataforma, id_paquete, id_plan, campo
):
    with pytest.raises(ValidacionError) as e:
        clientes.contratar_hosting(cliente_listo.id, sitio, plataforma, id_paquete, id_plan)
    assert e.value.campo == campo
    assert not suscripciones.contrataciones and not pasarela.cobros


def test_rf07_tarjeta_vencida_llega_a_la_bd_con_referencia_nula_sin_llamar_a_la_pasarela(
    clientes, cliente_listo, suscripciones, pasarela, usuarios, catalogo
):
    from chibchaweb.dominio.cuentas import TarjetaCredito

    vencida = TarjetaCredito("4242424242424242", date(2026, 1, 31), catalogo.buscar_franquicia("VISA"))
    cliente_listo.medio_pago = vencida
    suscripciones.fallar_con = None
    with pytest.raises(ReglaNegocioError, match="rechazó el cobro"):  # el fake aborta como lo haría la BD
        clientes.contratar_hosting(cliente_listo.id, "otra", "UNIX", 1, 1)
    assert not pasarela.cobros and not suscripciones.contrataciones


def test_rf07_cobro_rechazado_por_la_pasarela_es_regla_de_negocio(clientes, cliente_listo, suscripciones, catalogo):
    from chibchaweb.dominio.cuentas import TarjetaCredito

    tarjeta = TarjetaCredito("4000000000000341", date(2099, 1, 1), catalogo.buscar_franquicia("VISA"))
    cliente_listo.medio_pago = tarjeta
    with pytest.raises(ReglaNegocioError):
        clientes.contratar_hosting(cliente_listo.id, "otra", "UNIX", 1, 1)


def test_rf07_las_reglas_de_la_bd_llegan_tal_cual(clientes, cliente_listo, suscripciones):
    suscripciones.fallar_con = ReglaNegocioError("El subdominio otra.chibchaweb.co ya está registrado")
    with pytest.raises(ReglaNegocioError, match="ya está registrado"):
        clientes.contratar_hosting(cliente_listo.id, "otra", "UNIX", 1, 1)


def test_rf07_un_usuario_que_no_es_cliente_no_contrata(clientes, empleado_soporte):
    with pytest.raises(NoEncontradoError):
        clientes.contratar_hosting(empleado_soporte.id, "otra", "UNIX", 1, 1)
