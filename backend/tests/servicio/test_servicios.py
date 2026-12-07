"""Un camino feliz y el caso ``exito=false`` principal de cada servicio (con repositorios en memoria)."""

from datetime import date

from chibchaweb.adaptadores.simulados import FuenteLegadaSimulada
from chibchaweb.dominio.errores import ContingenciaActivaError
from chibchaweb.dominio.hospedaje import EstadoSuscripcion
from chibchaweb.dominio.soporte import EstadoTicket
from chibchaweb.servicio.dto import (
    CambiosPerfil,
    DatosDistribuidor,
    DatosEmpleado,
    DatosPago,
    DatosSolicitudDominio,
    DatosTicket,
    LiquidacionComision,
)
from tests.servicio.conftest import HOY


# --- ServicioAcceso (CU-AUTH-02, CU-AUTH-03) --------------------------------------------------------
def test_acceso_registrarse_crea_cliente_cuenta_y_suscripcion(mundo):
    r = mundo.acceso.registrarse(mundo.registro())
    assert r.exito and r.id_generado
    cliente = mundo.usuarios.buscar_por_id(r.id_generado)
    assert cliente.cuenta.identificador_externo == "dev|laura@correo.co"
    suscripcion = cliente.suscripciones[0]
    assert (
        suscripcion.sitio.subdominio == "tiendalaura.chibchaweb.co"
        and suscripcion.fecha_corte == suscripcion.fecha_inicio
    )


def test_acceso_tarjeta_rechazada_no_registra(mundo):
    pago = DatosPago("Carrera 7 # 40-10", "Bogotá", "110231", "4242424242420002", date(2099, 12, 1), "123", "VISA")
    registro = mundo.registro(pago=pago)
    v = mundo.acceso.validar_datos_pago(registro)
    assert not v.valido and v.errores[0].startswith("numeroTarjeta:")
    assert not mundo.acceso.registrarse(registro).exito and not mundo.usuarios.objetos


def test_acceso_iniciar_sesion_empleado_y_no_registrado(mundo):
    mundo.empleado(2, "soporte@chibchaweb.co")
    mundo.usuarios.buscar_por_correo("soporte@chibchaweb.co").vincular_cuenta(
        mundo.acceso._proveedor.autorizar("dev:soporte@chibchaweb.co")
    )
    r = mundo.acceso.iniciar_sesion("dev:soporte@chibchaweb.co")
    assert r.registrado and r.rol == "Soporte" and "ATENDER_TICKETS" in r.operaciones
    assert mundo.acceso.determinar_rol(r.id_usuario) == "Soporte"
    nuevo = mundo.acceso.iniciar_sesion("dev:otra@correo.co")
    assert not nuevo.registrado and nuevo.datos_autenticados.correo == "otra@correo.co"


# --- ServicioClientes (CU-CLI-02, CU-CLI-03) -------------------------------------------------------
def test_clientes_guardar_cambios_de_una_parte_y_eliminar_perfil(mundo):
    c = mundo.cliente()
    perfil = mundo.clientes.consultar_perfil(c.id).datos_personales
    assert mundo.clientes.consultar_perfil(c.id).datos_pago.numero_tarjeta == "•••• 4242"
    cambiado = type(perfil)(**{**perfil.__dict__, "telefono": "3109998888"})
    assert mundo.clientes.guardar_cambios(c.id, CambiosPerfil(datos_personales=cambiado)).exito
    assert mundo.usuarios.buscar_por_id(c.id).telefono == "3109998888"
    assert mundo.clientes.verificar_correo(c.id, "LAURA@correo.co").valido
    assert mundo.clientes.eliminar_perfil(c.id).exito
    assert not c.activo and c.suscripciones[0].estado is EstadoSuscripcion.CANCELADA


def test_clientes_mas_de_una_parte_o_correo_distinto_es_exito_false(mundo):
    c = mundo.cliente()
    assert mundo.clientes.guardar_cambios(c.id, CambiosPerfil(id_paquete=3, id_plan=2)).exito  # una parte: sí
    dos = CambiosPerfil(id_paquete=3, datos_pago=mundo.registro().pago)
    assert not mundo.clientes.guardar_cambios(c.id, dos).exito
    assert not mundo.clientes.verificar_correo(c.id, "otro@correo.co").valido


# --- ServicioEmpleados / ServicioDistribuidores -----------------------------------------------------
def test_empleados_crear_modificar_y_baja(mundo):
    datos = DatosEmpleado("Ana Ruiz", "A1", "ana@chibchaweb.co", "3001112233", 2)
    r = mundo.empleados.crear_empleado(datos)
    assert r.exito and mundo.usuarios.buscar_por_id(r.id_generado).rol.nombre == "Soporte"
    cambios = DatosEmpleado("Ana Ruiz", "A1", "ana@chibchaweb.co", "3001112233", 1)
    assert mundo.empleados.modificar_empleado(r.id_generado, cambios).exito
    assert mundo.usuarios.buscar_por_id(r.id_generado).rol.nombre == "Gestión"
    assert mundo.empleados.eliminar_empleado(r.id_generado).exito
    assert not mundo.empleados.modificar_empleado(r.id_generado, cambios).exito  # inactivo


def test_empleados_crear_lee_el_cargo_una_sola_vez(mundo):
    """D-27: la escritura no repite lecturas que ya hizo la validación."""
    lecturas = []
    original = mundo.catalogo.buscar_rol
    mundo.catalogo.buscar_rol = lambda id: lecturas.append(id) or original(id)
    assert mundo.empleados.crear_empleado(DatosEmpleado("Ana Ruiz", "A1", "ana@chibchaweb.co", "3001112233", 2)).exito
    assert lecturas == [2]


def test_empleados_correo_repetido_es_exito_false(mundo):
    datos = DatosEmpleado("Ana Ruiz", "A1", "ana@chibchaweb.co", "3001112233", 2)
    assert mundo.empleados.crear_empleado(datos).exito
    repetido = mundo.empleados.crear_empleado(DatosEmpleado("Otra", "A2", "ana@chibchaweb.co", "3", 2))
    assert not repetido.exito and "correo" in repetido.mensaje


def test_distribuidores_crear_genera_codigo_y_baja_doble_falla(mundo):
    r = mundo.distribuidores.crear_distribuidor(DatosDistribuidor("Dora Dist", "DOC1", "dora@correo.co", "3001"))
    d = mundo.usuarios.buscar_por_id(r.id_generado)
    assert r.exito and d.codigo.startswith("DIS-") and d.categoria.nombre() == "Básico"
    assert mundo.distribuidores.eliminar_distribuidor(d.id).exito
    assert not mundo.distribuidores.eliminar_distribuidor(d.id).exito
    assert not mundo.distribuidores.validar_distribuidor(DatosDistribuidor("", "", "x", "1")).valido


# --- ServicioConsultas ------------------------------------------------------------------------------
def test_consultas_listado_y_detalle_y_tipo_desconocido(mundo):
    c = mundo.cliente()
    listado = mundo.consultas.consultar_listado("CLIENTE")
    assert listado.exito and listado.registros == (f"{c.id}|Laura Gómez|laura@correo.co|true",)
    detalle = mundo.consultas.consultar_detalle("CLIENTE", c.id)
    assert "tarjeta: VISA •••• 4242" in detalle.detalle_registro
    assert not mundo.consultas.consultar_listado("OTRO").exito


# --- ServicioFacturacion (CU-FAC-01) ---------------------------------------------------------------
def test_facturacion_cobra_y_avanza_el_corte(mundo):
    c = mundo.cliente()
    assert mundo.facturacion.cargar_pago(HOY) == 1
    s = c.suscripciones[0]
    assert s.estado is EstadoSuscripcion.ACTIVA and s.fecha_corte == date(2027, 6, 1) and s.pagos[0].es_exitoso()


def test_facturacion_cuarto_fallo_suspende_y_avisa(mundo):
    c = mundo.cliente(numero="4242424242420341")
    s = c.suscripciones[0]
    for _ in range(4):
        s._fecha_proximo_intento = HOY  # el reintento ya venció (cada tres días)
        assert mundo.facturacion.cargar_pago(HOY) == 1
    assert s.estado is EstadoSuscripcion.SUSPENDIDA
    assert mundo.notificador.enviados and mundo.notificador.enviados[0][0] == "laura@correo.co"


# --- ServicioDominios (CU-DOM-01, CU-DOM-02) ---------------------------------------------------------
def test_dominios_enviar_y_luego_registrar_queda_enviada(mundo):
    c = mundo.cliente()
    datos = DatosSolicitudDominio(c.id, "TiendaLaura", ".co")
    assert mundo.dominios.validar_solicitud(datos).valido
    envio = mundo.dominios.generar_y_enviar_solicitud_xml(datos)
    assert envio.exito and "<nombre>tiendalaura</nombre>" in envio.xml_generado
    assert not mundo.solicitudes.objetos  # enviar no escribe
    r = mundo.dominios.registrar_solicitud_dominio(datos)
    guardada = mundo.solicitudes.objetos[r.id_generado]
    assert r.exito and guardada.estado.value == "ENVIADA" and guardada.fecha_envio is not None


def test_dominios_registrador_caido_registra_pendiente_de_reenvio(mundo):
    c = mundo.cliente()
    datos = DatosSolicitudDominio(c.id, "caida", ".com")
    envio = mundo.dominios.generar_y_enviar_solicitud_xml(datos)
    assert not envio.exito and envio.causa
    r = mundo.dominios.registrar_solicitud_dominio(datos)
    assert mundo.solicitudes.objetos[r.id_generado].estado.value == "PENDIENTE_REENVIO"
    assert not mundo.dominios.validar_solicitud(DatosSolicitudDominio(c.id, "-malo-", ".xyz")).valido


def test_dominios_registrar_sin_envio_previo_queda_registrada_y_el_resultado_se_consume(mundo):
    c = mundo.cliente()
    datos = DatosSolicitudDominio(c.id, "sinenvio", ".org")
    r = mundo.dominios.registrar_solicitud_dominio(datos)
    assert mundo.solicitudes.objetos[r.id_generado].estado.value == "REGISTRADA"
    mundo.dominios.generar_y_enviar_solicitud_xml(datos)
    mundo.dominios.registrar_solicitud_dominio(datos)
    assert mundo.dominios.registrar_solicitud_dominio(datos).exito  # el resultado ya se consumió: REGISTRADA
    assert [s.estado.value for s in mundo.solicitudes.objetos.values()].count("ENVIADA") == 1


def test_dominios_registrar_es_una_sola_escritura_y_en_contingencia_si_falla(mundo):
    c = mundo.cliente()
    datos = DatosSolicitudDominio(c.id, "tiendaz", ".net")
    mundo.dominios.generar_y_enviar_solicitud_xml(datos)
    escrituras = []

    def insertar(objeto):
        escrituras.append(objeto)
        raise ContingenciaActivaError("BD caída")

    mundo.solicitudes.insertar = insertar
    mundo.solicitudes.actualizar = lambda objeto: escrituras.append(objeto)
    r = mundo.dominios.registrar_solicitud_dominio(datos)
    assert r.exito and r.en_contingencia and len(escrituras) == 1


# --- ServicioComisiones (CU-COM-01, CU-COM-02) ---------------------------------------------------------
def test_comisiones_liquida_y_emite_el_cheque(mundo):
    d = mundo.distribuidor()
    c = mundo.cliente()
    c.asociar_distribuidor(d)
    d.agregar_referido(c)
    mundo.pago_exitoso(c.suscripciones[0])
    assert mundo.comisiones_servicio.calcular_comision(HOY) == 1
    comision = mundo.comisiones.objetos[1]
    assert comision.cheque.monto == comision.calcular_monto() and str(comision.cheque.monto) == "5.40"
    assert comision.cheque.numero.startswith("CHQ-2026-") and d.fecha_proxima_liquidacion == date(2027, 1, 1)
    assert mundo.comisiones_servicio.calcular_comision(HOY) == 0  # ya liquidado


def test_comisiones_cheque_repetido_es_exito_false_y_liquidacion_atascada_avisa(mundo):
    d = mundo.distribuidor()
    c = mundo.cliente()
    c.asociar_distribuidor(d)
    d.agregar_referido(c)
    mundo.pago_exitoso(c.suscripciones[0])
    mundo.comisiones_servicio.calcular_comision(HOY)
    repetido = mundo.comisiones_servicio.generar_cheque(
        LiquidacionComision(1, d.id, mundo.comisiones.objetos[1].calcular_monto())
    )
    assert not repetido.exito

    d2 = mundo.distribuidor("dos@correo.co")
    d2._codigo = "DIS-ZZZ999"
    mundo.usuarios.actualizar(d2)

    def romper(*_):
        raise RuntimeError("falla")

    d2.liquidar = romper  # type: ignore[method-assign]
    for _ in range(3):
        mundo.comisiones_servicio.calcular_comision(HOY)
    assert mundo.notificador.enviados[-1][0] == "admin@chibchaweb.co"


# --- ServicioSoporte (CU-SOP-01..03) ----------------------------------------------------------------------
def test_soporte_registrar_escalar_y_resolver(mundo):
    c = mundo.cliente()
    agente = mundo.empleado(2, "soporte@chibchaweb.co")
    r = mundo.soporte.registrar_ticket(DatosTicket(c.id, "RENDIMIENTO", "El sitio va lento"))
    assert r.exito and mundo.tickets.objetos[r.id_generado].nivel_actual.nombre == "Soporte"
    assert mundo.soporte.consultar_tickets_diario(date.today()).registros
    assert mundo.soporte.escalar_ticket(r.id_generado, agente.id, "Pasa a gestión").exito
    assert mundo.tickets.objetos[r.id_generado].estado is EstadoTicket.ESCALADO
    assert mundo.soporte.marcar_resuelto(r.id_generado, agente.id, "Resuelto").exito


def test_soporte_ultimo_nivel_o_sin_observacion_es_exito_false(mundo):
    c = mundo.cliente()
    agente = mundo.empleado(2, "soporte@chibchaweb.co")
    id_ticket = mundo.soporte.registrar_ticket(DatosTicket(c.id, "OTRA", "Algo")).id_generado
    assert not mundo.soporte.marcar_resuelto(id_ticket, agente.id, "  ").exito
    assert mundo.soporte.escalar_ticket(id_ticket, agente.id, "a gestión").exito
    assert mundo.soporte.escalar_ticket(id_ticket, agente.id, "a desarrollo").exito
    ultimo = mundo.soporte.escalar_ticket(id_ticket, agente.id, "más")
    assert not ultimo.exito and "último nivel" in ultimo.mensaje
    assert not mundo.soporte.validar_ticket(DatosTicket(c.id, "NADA", "")).valido


# --- ServicioMigracion (CU-MIG-01) ----------------------------------------------------------------------------
def test_migracion_simula_ejecuta_y_reporta(mundo):
    admin = mundo.empleado(3, "admin@chibchaweb.co")
    mundo.fuente = FuenteLegadaSimulada()
    mundo.migracion._fuente = mundo.fuente
    sim = mundo.migracion.simular_migracion(admin.id)
    assert sim.exito and sim.registros_leidos == 32
    log = mundo.migracion.generar_log_simulacion(sim.id_proceso)
    assert (log.registros_validos, log.registros_invalidos) == (15, 17)
    ejecucion = mundo.migracion.ejecutar_migracion(sim.id_proceso)
    assert ejecucion.exito and ejecucion.estado == "EJECUTADA" and mundo.unidad.llamadas == ["iniciar", "confirmar"]
    reporte = mundo.migracion.generar_reporte_final(sim.id_proceso)
    assert reporte.clientes_migrados > 0 and reporte.pagos_migrados > 0


def test_migracion_proceso_no_ejecutable_es_exito_false(mundo):
    admin = mundo.empleado(3, "admin@chibchaweb.co")
    mundo.migracion._fuente = FuenteLegadaSimulada()
    id_proceso = mundo.migracion.simular_migracion(admin.id).id_proceso
    assert mundo.migracion.cancelar_migracion(id_proceso).exito
    assert not mundo.migracion.ejecutar_migracion(id_proceso).exito
    assert not mundo.migracion.cancelar_migracion(id_proceso).exito


# --- ServicioContingencia (RT04) ------------------------------------------------------------------------------
def test_contingencia_cambia_algoritmo_y_sincroniza(mundo):
    mundo.gestor.respaldar("Ticket.insertar", "{}")
    assert mundo.contingencia.cambiar_algoritmo_cifrado("ChaCha20").exito
    assert mundo.gestor.algoritmo.nombre() == "ChaCha20"
    r = mundo.contingencia.sincronizar_respaldo()
    assert r.exito and mundo.tickets.restaurados == ["{}"] and mundo.gestor.recuperar_pendientes() == []
    assert mundo.unidad.llamadas == ["iniciar", "confirmar"]


def test_contingencia_algoritmo_desconocido_o_evento_fallido_es_exito_false(mundo):
    assert not mundo.contingencia.cambiar_algoritmo_cifrado("Blowfish").exito
    mundo.gestor.respaldar("Ticket.insertar", "{}")
    mundo.tickets.fallar_restaurar_en = 0
    r = mundo.contingencia.sincronizar_respaldo()
    assert not r.exito and mundo.unidad.llamadas == ["iniciar", "revertir"]
    assert len(mundo.gestor.recuperar_pendientes()) == 1  # el respaldo se conserva
