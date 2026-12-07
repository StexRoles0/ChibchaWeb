"""RT04 con la BD caída DE VERDAD (D-30): se cortan los sockets de PostgreSQL.

Un 202 solo se produce si la conexión se pierde en la propia escritura del agregado: aquí se corta justo antes de
guardar (el servicio ya leyó lo que necesitaba). Con la BD completamente caída toda lectura responde 503.
"""

from unittest import mock

from config.contenedor import contenedor
from config.sincronizacion import ejecutar_ciclo
from tests.web.conftest import BASE, assert_error, cliente_en_sesion


def test_con_la_bd_cortada_la_lectura_es_503_y_el_comando_se_niega(bd):
    cliente = cliente_en_sesion("lectura@correo.co", sitio="lectura")
    bd.cortar()
    assert_error(cliente.get(f"{BASE}/clientes/me"), 503, "CONTINGENCIA")
    bd.restablecer()
    assert cliente.get(f"{BASE}/clientes/me").status_code == 200


def test_escritura_respaldada_responde_202_y_se_sincroniza_sola_al_volver(bd):
    cliente = cliente_en_sesion("respaldo@correo.co", sitio="respaldo")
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
    assert len(contenedor().gestor.recuperar_pendientes()) == 1  # el 202 rotó el algoritmo y el evento sigue legible

    ejecutar_ciclo()  # sigue caída: el ciclo no rompe y el respaldo queda intacto (RN-38)
    assert len(contenedor().gestor.recuperar_pendientes()) == 1

    bd.restablecer()
    ejecutar_ciclo()  # un ciclo del hilo: la BD volvió y el respaldo se sincroniza solo
    assert contenedor().gestor.recuperar_pendientes() == []
    assert any(t.descripcion == ticket["descripcion"] for t in contenedor().tickets.buscar_por_filtro("caída"))
