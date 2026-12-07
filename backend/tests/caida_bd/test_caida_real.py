"""RT04 con la BD caída DE VERDAD (D-30): se cortan los sockets de PostgreSQL.

Un 202 solo se produce si la conexión se pierde en la propia escritura del agregado: aquí se corta justo antes de
guardar (el servicio ya leyó lo que necesitaba). Con la BD completamente caída toda lectura responde 503.
"""

from unittest import mock

from config.contenedor import contenedor
from tests.web.conftest import BASE, assert_error, cliente_en_sesion, empleado_en_sesion


def test_con_la_bd_cortada_la_lectura_es_503_y_el_comando_se_niega(bd):
    cliente = cliente_en_sesion("lectura@correo.co", sitio="lectura")
    bd.cortar()
    assert_error(cliente.get(f"{BASE}/clientes/me"), 503, "CONTINGENCIA")
    bd.restablecer()
    assert cliente.get(f"{BASE}/clientes/me").status_code == 200


def test_escritura_respaldada_responde_202_y_se_sincroniza_al_volver(bd):
    cliente = cliente_en_sesion("respaldo@correo.co", sitio="respaldo")
    admin = empleado_en_sesion("admin@chibchaweb.co")
    ticket = {"categoria": "OTRA", "descripcion": "Reporte durante la caída"}
    # La BD se corta justo al escribir el ticket: el mapeador respalda el evento y avisa.
    original = contenedor().tickets._escribir

    def cortar_y_escribir(operacion, objeto, accion):
        bd.cortar()
        bd._soltar_conexion_de_django()
        return original(operacion, objeto, accion)

    with mock.patch.object(contenedor().tickets, "_escribir", cortar_y_escribir):
        r = cliente.post(f"{BASE}/tickets", ticket, format="json")
    assert r.status_code == 202 and r.json()["enContingencia"] is True
    assert_error(admin.post(f"{BASE}/contingencia/sincronizacion", format="json"), 503, "CONTINGENCIA")  # sigue caída

    bd.restablecer()
    sync = admin.post(f"{BASE}/contingencia/sincronizacion", format="json")
    assert sync.status_code == 200 and sync.json()["exito"] and "1 eventos" in sync.json()["mensaje"]
    assert contenedor().gestor.recuperar_pendientes() == []
    assert any(t.descripcion == ticket["descripcion"] for t in contenedor().tickets.buscar_por_filtro("caída"))
