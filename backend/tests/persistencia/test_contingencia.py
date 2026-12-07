"""RT04: si la BD falla, TODOS los mapeadores que escriben (tickets incluidos) respaldan el evento cifrado y
`restaurar` lo reaplica (RN-36, RN-37). La migración no respalda: se revierte con la UnidadDeTrabajo."""

import json
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from unittest import mock

import pytest
from django.db import InterfaceError, OperationalError
from django.db.models import Model
from django.db.models.query import QuerySet

from chibchaweb.dominio._comun import ZONA
from chibchaweb.dominio.cuentas import Distribuidor
from chibchaweb.dominio.dominios_web import EstadoSolicitud, SolicitudDominio
from chibchaweb.dominio.errores import ContingenciaActivaError
from chibchaweb.dominio.facturacion import Cheque, EstadoPago, Pago
from chibchaweb.dominio.hospedaje import EstadoSuscripcion
from chibchaweb.dominio.migracion import ProcesoMigracion
from chibchaweb.dominio.respaldo import ArchivoPlano, CifradoChaCha20, CifradoTwofish, GestorContingencia
from chibchaweb.dominio.soporte import CategoriaTicket, EstadoTicket, Ticket
from chibchaweb.persistencia.mapeadores import MapeadorUsuario
from chibchaweb.persistencia.transacciones import UnidadDeTrabajoBD
from chibchaweb.transaccion import transaccion
from tests.falsos import PasarelaPagoFalsa

CLAVE = bytes(range(32))


@contextmanager
def bd_caida(error=OperationalError):
    """Simula la caída de la BD: toda escritura del ORM falla con OperationalError."""
    with (
        mock.patch.object(Model, "save", side_effect=error("conexión perdida")),
        mock.patch.object(QuerySet, "update", side_effect=error("conexión perdida")),
    ):
        yield


def sincronizar(gestor, **repos):
    """Hace lo que hará ServicioContingencia: reparte cada evento al repositorio que le corresponde."""
    eventos = gestor.recuperar_pendientes()
    for evento in eventos:
        tipo, contenido = evento.split("|", 1)
        assert repos[tipo.split(".")[0]].restaurar(contenido) is True
    assert gestor.confirmar_sincronizacion() is True
    return [e.split("|", 1)[0] for e in eventos]


def lineas(ruta):
    return ruta.read_text(encoding="utf-8").splitlines()


# --- MapeadorUsuario -------------------------------------------------------------------------------


def test_usuario_insertar_respalda_y_restaura(usuarios, gestor, ruta_respaldo, nuevo_cliente):
    c = nuevo_cliente(correo="caida@correo.co")
    with bd_caida(), pytest.raises(ContingenciaActivaError, match="quedó respaldada"):
        usuarios.insertar(c)
    assert c.id is None and usuarios.buscar_por_correo("caida@correo.co") is None
    cabecera, linea = lineas(ruta_respaldo)
    assert cabecera == "#ALGORITMO AES"
    assert "caida@correo.co" not in linea and "4242424242424242" not in linea and "Usuario" not in linea  # cifrado
    contenido = gestor.recuperar_pendientes()[0]
    assert contenido.startswith("Usuario.insertar|")
    assert "caida@correo.co" in contenido and "4242424242424242" in contenido
    assert '"123"' not in contenido  # el código de seguridad (CVV) nunca se respalda
    assert "codigo_seguridad" not in contenido and "codigoSeguridad" not in contenido
    assert sincronizar(gestor, Usuario=usuarios) == ["Usuario.insertar"]
    assert lineas(ruta_respaldo) == []
    restaurado = usuarios.buscar_por_correo("caida@correo.co")
    assert restaurado.medio_pago.numero == "4242424242424242" and restaurado.residencia.ciudad == "Bogotá"
    assert restaurado.fecha_registro == c.fecha_registro


def test_usuario_actualizar_respalda_y_restaura(usuarios, gestor, cliente):
    cliente.nombre = "Laura Nueva"
    with bd_caida(InterfaceError), pytest.raises(ContingenciaActivaError):
        usuarios.actualizar(cliente)
    assert usuarios.buscar_por_id(cliente.id).nombre == "Laura Nueva"  # el mapa en memoria ya refleja el cambio (D-27)
    assert sincronizar(gestor, Usuario=usuarios) == ["Usuario.actualizar"]
    assert usuarios.buscar_por_id(cliente.id).nombre == "Laura Nueva"


def test_distribuidor_se_respalda_con_su_categoria_y_su_fecha_de_liquidacion(usuarios, gestor):
    d = Distribuidor("Caído SAS", "caido@x.co", "601", "9001", "DIS-CAIDO1", fecha_proxima_liquidacion=date(2027, 1, 5))
    d.registrar_intento_fallido()
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        usuarios.insertar(d)
    sincronizar(gestor, Usuario=usuarios)
    restaurado = usuarios.buscar_distribuidor_por_codigo("DIS-CAIDO1")
    assert restaurado.documento == "9001" and restaurado.categoria.nombre() == "Básico"
    assert restaurado.intentos_liquidacion == 1 and restaurado.fecha_proxima_liquidacion == date(2027, 1, 5)


def test_usuario_actualizar_de_un_inexistente_no_respalda_y_devuelve_false(usuarios, ruta_respaldo):
    fantasma = Distribuidor("F", "f@x.co", "1", "1", "DIS-FANTA1", id=999999)
    assert usuarios.actualizar(fantasma) is False
    assert not ruta_respaldo.exists()


# --- MapeadorSuscripcion ---------------------------------------------------------------------------


def test_suscripcion_insertar_cobro_y_cancelacion_se_respaldan_en_orden(
    suscripciones, gestor, ruta_respaldo, cliente, nueva_suscripcion
):
    s = nueva_suscripcion(cliente)
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        suscripciones.insertar(s)
    sincronizar(gestor, Suscripcion=suscripciones)
    (existente,) = suscripciones.buscar_por_filtro("tiendalaura")
    assert existente.sitio.subdominio == "tiendalaura.chibchaweb.com"

    # recargada desde la BD: cobrar durante la caída; un solo evento lleva pago, corte y estado
    pago = existente.cobrar(PasarelaPagoFalsa())
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        suscripciones.actualizar(existente)
    assert pago.id is None
    assert sincronizar(gestor, Suscripcion=suscripciones) == ["Suscripcion.actualizar"]
    final = suscripciones.buscar_por_id(existente.id)
    assert len(final.pagos) == 1 and final.pagos[0].referencia_franquicia == pago.referencia_franquicia
    assert final.fecha_corte == existente.fecha_corte  # el corte avanzado viaja en el mismo evento
    final.cancelar()
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        suscripciones.actualizar(final)
    assert sincronizar(gestor, Suscripcion=suscripciones) == ["Suscripcion.actualizar"]  # RN-37: orden escrito
    assert suscripciones.buscar_por_id(existente.id).estado is EstadoSuscripcion.CANCELADA


def test_un_cobro_fallido_respaldado_restaura_la_mora(suscripciones, gestor, cliente, nueva_suscripcion):
    s = nueva_suscripcion(cliente)
    suscripciones.insertar(s)

    class Rechaza(PasarelaPagoFalsa):
        def cobrar(self, medio, monto):
            return ""

    s.cobrar(Rechaza())
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        suscripciones.actualizar(s)
    sincronizar(gestor, Suscripcion=suscripciones)
    final = suscripciones.buscar_por_id(s.id)
    assert (final.estado, final.intentos_fallidos) == (EstadoSuscripcion.EN_MORA, 1)
    assert final.fecha_proximo_intento == s.fecha_proximo_intento and [p.estado for p in final.pagos] == [
        EstadoPago.FALLIDO
    ]


# --- MapeadorComision ------------------------------------------------------------------------------


def test_comision_insertar_y_cheque_se_respaldan(
    comisiones, suscripciones, usuarios, gestor, nuevo_cliente, distribuidor, nueva_suscripcion
):
    referido = nuevo_cliente(correo="ref@correo.co")
    referido.asociar_distribuidor(distribuidor)
    distribuidor.agregar_referido(referido)
    usuarios.insertar(referido)
    s = nueva_suscripcion(referido, "ref")
    fecha = datetime(2026, 11, 5, tzinfo=ZONA)
    s.agregar_pago(Pago(Decimal("50.00"), EstadoPago.EXITOSO, s, fecha=fecha, referencia_franquicia="X"))
    suscripciones.insertar(s)
    [raiz] = usuarios.buscar_distribuidores_por_liquidar(date(2026, 12, 1))
    c = raiz.liquidar(date(2026, 12, 1))
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        comisiones.insertar(c)
    assert c.id is None
    sincronizar(gestor, Comision=comisiones)
    (guardada,) = comisiones.buscar_por_filtro("Básico")
    assert guardada.calcular_monto() == Decimal("5.00") and len(guardada.pagos_base) == 1

    guardada.asociar_cheque(Cheque("CHQ-2026-000077", "Andes", Decimal("5.00"), date(2027, 1, 1)))
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        comisiones.actualizar(guardada)
    assert comisiones.buscar_por_id(guardada.id).cheque is None
    assert sincronizar(gestor, Comision=comisiones) == ["Comision.actualizar"]
    assert comisiones.buscar_por_id(guardada.id).cheque.numero == "CHQ-2026-000077"


# --- MapeadorSolicitudDominio ----------------------------------------------------------------------


def test_solicitud_insertar_y_actualizar_se_respaldan(solicitudes, gestor, cliente):
    s = SolicitudDominio("caida", ".co", cliente)
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        solicitudes.insertar(s)
    sincronizar(gestor, SolicitudDominio=solicitudes)
    (guardada,) = solicitudes.buscar_por_solicitante(cliente.id)
    assert guardada.enviar(RegistradorFalloDeRed(), "<xml/>") is False
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        solicitudes.actualizar(guardada)
    sincronizar(gestor, SolicitudDominio=solicitudes)
    assert solicitudes.buscar_por_id(guardada.id).estado is EstadoSolicitud.PENDIENTE_REENVIO


class RegistradorFalloDeRed:
    def enviar(self, documento):
        return False


# --- MapeadorTicket (RT04 ahora cubre todas las escrituras) ------------------------------------------


def test_ticket_insertar_y_actualizar_se_respaldan(tickets, gestor, cliente, catalogo, empleado_soporte, ruta_respaldo):
    inicial = catalogo.buscar_nivel_inicial()
    t = Ticket("Sin correo", CategoriaTicket.CORREO, cliente, inicial)
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        tickets.insertar(t)
    assert t.id is None and tickets.buscar_abiertos() == []
    assert sincronizar(gestor, Ticket=tickets) == ["Ticket.insertar"]
    (guardado,) = tickets.buscar_abiertos()
    assert guardado.descripcion == "Sin correo"

    assert guardado.escalar(catalogo.buscar_nivel_siguiente(inicial), empleado_soporte, "A gestión")
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        tickets.actualizar(guardado)
    assert tickets.buscar_por_id(guardado.id).estado is EstadoTicket.ABIERTO
    assert sincronizar(gestor, Ticket=tickets) == ["Ticket.actualizar"]
    final = tickets.buscar_por_id(guardado.id)
    assert final.estado is EstadoTicket.ESCALADO and [m.observacion for m in final.historial()] == ["A gestión"]
    assert final.nivel_actual.nombre == "Gestión"


def test_ticket_insertar_con_movimientos_se_restaura_completo(tickets, gestor, cliente, catalogo, empleado_soporte):
    inicial = catalogo.buscar_nivel_inicial()
    t = Ticket("Con historial", CategoriaTicket.OTRA, cliente, inicial)
    t.resolver(empleado_soporte, "Resuelto de una vez")
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        tickets.insertar(t)
    sincronizar(gestor, Ticket=tickets)
    (guardado,) = tickets.buscar_por_filtro("historial")
    assert guardado.estado is EstadoTicket.RESUELTO and guardado.ultimo_movimiento().responsable.id == (
        empleado_soporte.id
    )


# --- comportamiento común ---------------------------------------------------------------------------


def test_cambiar_el_algoritmo_vuelve_a_cifrar_los_pendientes_y_se_sincronizan(
    usuarios, gestor, ruta_respaldo, nuevo_cliente
):
    for n in range(2):
        with bd_caida(), pytest.raises(ContingenciaActivaError):
            usuarios.insertar(nuevo_cliente(correo=f"c{n}@correo.co"))
    antes = lineas(ruta_respaldo)
    assert gestor.cambiar_algoritmo(CifradoChaCha20(CLAVE)) is True
    despues = lineas(ruta_respaldo)
    assert despues[0] == "#ALGORITMO ChaCha20" and despues[1:] != antes[1:] and len(despues) == 3
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        usuarios.insertar(nuevo_cliente(correo="c2@correo.co"))  # el nuevo respaldo usa el algoritmo activo
    assert gestor.cambiar_algoritmo(CifradoTwofish(CLAVE)) is True
    assert lineas(ruta_respaldo)[0] == "#ALGORITMO Twofish" and len(lineas(ruta_respaldo)) == 4
    sincronizar(gestor, Usuario=usuarios)
    assert all(usuarios.buscar_por_correo(f"c{n}@correo.co") for n in range(3))


def test_error_de_integridad_no_es_contingencia(usuarios, cliente, nuevo_cliente, ruta_respaldo):
    from chibchaweb.dominio.errores import DuplicadoError

    with pytest.raises(DuplicadoError):
        usuarios.insertar(nuevo_cliente())
    assert not ruta_respaldo.exists()


def test_si_el_respaldo_no_esta_disponible_se_propaga_el_error_de_la_bd(nuevo_cliente, tmp_path):
    ocupado = tmp_path / "archivo"
    ocupado.write_text("x")
    gestor = GestorContingencia(CifradoChaCha20(CLAVE), ArchivoPlano(str(ocupado / "dentro" / "respaldo.log")))
    usuarios = MapeadorUsuario(gestor)  # el padre del medio es un archivo: no está disponible
    with bd_caida(), pytest.raises(OperationalError):
        usuarios.insertar(nuevo_cliente(correo="x@correo.co"))


def test_respaldar_serializa_el_objeto_con_el_nombre_de_la_raiz(usuarios, suscripciones, gestor, nuevo_cliente):
    """``Mapeador._respaldar(operacion, objeto)`` devuelve el resultado del gestor (``True`` si lo escribió)."""
    assert usuarios._respaldar("insertar", nuevo_cliente(correo="manual@correo.co")) is True
    assert gestor.recuperar_pendientes()[0].startswith("Usuario.insertar|")
    assert usuarios._nombre_tabla == "usuario" and usuarios._gestor is gestor and suscripciones._gestor is gestor


def test_la_migracion_no_respalda_se_revierte(migraciones, usuarios, ruta_respaldo):
    p = ProcesoMigracion(usuarios.buscar_empleados("admin@")[0], migraciones._creador)
    with bd_caida(), pytest.raises(OperationalError):
        migraciones.insertar(p)
    assert not ruta_respaldo.exists()


# --- lecturas con la BD caída -------------------------------------------------------------------------


def test_registro_respaldado_incluye_la_suscripcion_y_restaurar_recrea_ambos(
    usuarios, suscripciones, gestor, ruta_respaldo, nuevo_cliente, nueva_suscripcion
):
    c = nuevo_cliente(correo="nuevo@correo.co")
    nueva_suscripcion(c, "sitionuevo")
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        usuarios.insertar(c)
    assert "sitionuevo" in gestor.recuperar_pendientes()[0] and "sitionuevo" not in "".join(lineas(ruta_respaldo))
    assert sincronizar(gestor, Usuario=usuarios) == ["Usuario.insertar"]
    restaurado = usuarios.buscar_por_correo("nuevo@correo.co")
    (s,) = restaurado.suscripciones
    assert s.sitio.subdominio == "sitionuevo.chibchaweb.com" and s.estado is EstadoSuscripcion.ACTIVA
    assert s.paquete.id == 2 and s.plan.id == 3
    assert [x.sitio.subdominio for x in suscripciones.buscar_por_filtro("sitionuevo")] == ["sitionuevo.chibchaweb.com"]


def test_insertar_normal_no_escribe_la_suscripcion_la_escribe_su_mapeador(
    usuarios, suscripciones, nuevo_cliente, nueva_suscripcion
):
    c = nuevo_cliente(correo="normal@correo.co")
    s = nueva_suscripcion(c, "sitionormal")
    usuarios.insertar(c)
    assert suscripciones.buscar_por_filtro("sitionormal") == []
    suscripciones.insertar(s)
    assert len(suscripciones.buscar_por_filtro("sitionormal")) == 1


def test_una_lectura_con_la_bd_caida_es_contingencia_y_no_respalda(
    usuarios, suscripciones, comisiones, solicitudes, tickets, migraciones, catalogo, ruta_respaldo
):
    lecturas = [
        lambda: usuarios.buscar_por_id(1),
        lambda: usuarios.buscar_por_correo("a@b.co"),
        lambda: usuarios.buscar_clientes(""),
        lambda: usuarios.buscar_distribuidores_por_liquidar(date(2026, 1, 1)),
        lambda: suscripciones.buscar_por_cobrar(date(2026, 1, 1)),
        lambda: comisiones.buscar_por_filtro(""),
        lambda: solicitudes.buscar_por_solicitante(1),
        lambda: tickets.buscar_abiertos(),
        lambda: migraciones.buscar_por_filtro(""),
        lambda: catalogo.listar_paquetes(),
        lambda: catalogo.buscar_nivel_inicial(),
        lambda: usuarios._existe(1),
    ]
    for lectura in lecturas:
        for error in (OperationalError, InterfaceError):
            with (
                mock.patch.object(QuerySet, "_fetch_all", side_effect=error("sin conexión")),
                mock.patch("chibchaweb.persistencia.mapeadores.base.connection.cursor", side_effect=error("caída")),
                pytest.raises(ContingenciaActivaError),
            ):
                lectura()
    assert not ruta_respaldo.exists() or lineas(ruta_respaldo) == []


# --- D-33: un evento respaldado debe ser autosuficiente ---------------------------------------------


def _distribuidor(n):
    return Distribuidor(f"Dist {n}", f"caida{n}@x.co", "601", f"80{n}", f"DIS-CAI{n:03d}")


def test_d33_caida_tras_una_escritura_previa_de_la_transaccion_no_respalda(usuarios, gestor, ruta_respaldo):
    with transaccion():
        usuarios.insertar(_distribuidor(1))  # escritura previa dentro de la misma transacción
        with bd_caida(), pytest.raises(ContingenciaActivaError, match="no quedó respaldada"):
            usuarios.insertar(_distribuidor(2))
    assert not ruta_respaldo.exists() or lineas(ruta_respaldo) == []  # ningún evento huérfano
    assert gestor.recuperar_pendientes() == []


def test_d33_caida_en_la_primera_escritura_de_la_transaccion_respalda_y_se_sincroniza(usuarios, gestor, ruta_respaldo):
    with transaccion(), bd_caida(), pytest.raises(ContingenciaActivaError, match="quedó respaldada"):
        usuarios.insertar(_distribuidor(3))
    assert len(lineas(ruta_respaldo)) == 2  # cabecera + evento
    assert sincronizar(gestor, Usuario=usuarios) == ["Usuario.insertar"]
    assert usuarios.buscar_por_correo("caida3@x.co") is not None


def test_d33_la_cuenta_se_reinicia_al_cerrar_la_transaccion(usuarios, gestor, ruta_respaldo):
    with transaccion():
        usuarios.insertar(_distribuidor(4))
    with transaccion(), bd_caida(), pytest.raises(ContingenciaActivaError, match="quedó respaldada"):
        usuarios.insertar(_distribuidor(5))  # transacción nueva: sin escrituras previas
    assert len(lineas(ruta_respaldo)) == 2


# --- operación reversible (migración): se revierte, no se respalda ------------------------------------


def test_una_unidad_de_trabajo_no_respalda_aunque_sea_la_primera_escritura(usuarios, gestor, ruta_respaldo):
    unidad = UnidadDeTrabajoBD()
    unidad.iniciar()
    with bd_caida(), pytest.raises(ContingenciaActivaError, match="no quedó respaldada"):
        usuarios.insertar(_distribuidor(6))
    unidad.revertir()
    assert not ruta_respaldo.exists() or lineas(ruta_respaldo) == []
    assert gestor.recuperar_pendientes() == []
    # fuera de la unidad la escritura vuelve a respaldarse
    with bd_caida(), pytest.raises(ContingenciaActivaError, match="quedó respaldada"):
        usuarios.insertar(_distribuidor(7))
    assert len(lineas(ruta_respaldo)) == 2


# --- eventos malformados: restaurar devuelve False (no KeyError/IntegrityError) -----------------------


def _evento_de_solicitud(solicitudes, gestor, cliente):
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        solicitudes.insertar(SolicitudDominio("rota", "co", cliente))
    return json.loads(gestor.recuperar_pendientes()[0].split("|", 1)[1])


def test_restaurar_usuario_actualizar_sin_campos_devuelve_false(usuarios):
    assert usuarios.restaurar('{"_operacion":"actualizar","id":9999}') is False


@pytest.mark.parametrize("repo", ["usuarios", "suscripciones", "comisiones", "solicitudes", "tickets"])
@pytest.mark.parametrize("contenido", ["no es json", "{}", '{"_operacion":"insertar"}', "[]", "null"])
def test_restaurar_contenido_malformado_devuelve_false(request, repo, contenido):
    assert request.getfixturevalue(repo).restaurar(contenido) is False


def test_restaurar_solicitud_que_rompe_un_check_devuelve_false_y_no_deja_filas(solicitudes, gestor, cliente):
    datos = _evento_de_solicitud(solicitudes, gestor, cliente)
    datos |= {"estado": "ENVIADA", "fecha_envio": None}
    assert solicitudes.restaurar(json.dumps(datos)) is False
    assert solicitudes.buscar_por_solicitante(cliente.id) == []


def test_restaurar_no_toca_un_duplicado_unique(usuarios, cliente, nuevo_cliente, gestor):
    otro = nuevo_cliente(correo="dup@correo.co")
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        usuarios.insertar(otro)
    datos = json.loads(gestor.recuperar_pendientes()[0].split("|", 1)[1]) | {"correo": cliente.correo}
    assert usuarios.restaurar(json.dumps(datos)) is False
    assert usuarios.buscar_por_correo("dup@correo.co") is None


def test_restaurar_con_la_bd_caida_es_contingencia(usuarios, nuevo_cliente, gestor):
    with bd_caida(), pytest.raises(ContingenciaActivaError):
        usuarios.insertar(nuevo_cliente(correo="espera@correo.co"))
    contenido = gestor.recuperar_pendientes()[0].split("|", 1)[1]
    with bd_caida(), pytest.raises(ContingenciaActivaError, match="restaurar"):
        usuarios.restaurar(contenido)
