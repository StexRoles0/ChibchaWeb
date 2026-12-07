"""Prueba de humo del andamiaje y del contenedor (composition root)."""

import pytest
from django.conf import settings

from chibchaweb.adaptadores import simulados
from chibchaweb.persistencia import mapeadores
from chibchaweb.servicio import interfaces
from config.contenedor import contenedor


@pytest.fixture(autouse=True)
def limpiar_cache():
    contenedor.cache_clear()
    yield
    contenedor.cache_clear()


def test_configuracion_basica():
    assert settings.USE_TZ is True and settings.TIME_ZONE == "America/Bogota"
    assert settings.ROOT_URLCONF == "config.urls"


def test_contenedor_arma_todo_sin_bd_y_es_unico():
    """Sin la marca django_db cualquier consulta fallaría: el contenedor debe poder armarse con la BD caída."""
    c = contenedor()
    assert c is contenedor()
    for mapeador in (c.usuarios, c.suscripciones, c.comisiones, c.solicitudes, c.tickets, c.migraciones):
        assert mapeador._gestor is c.gestor  # un solo gestor por proceso
    assert isinstance(c.catalogo, mapeadores.MapeadorCatalogo)
    assert isinstance(c.migraciones._creador, type(c.creador_migracion))
    assert isinstance(c.notificador, simulados.NotificadorConsola)  # SIMULAR_EXTERNOS por defecto en desarrollo
    assert [a.nombre() for a in c.algoritmos] == ["AES", "ChaCha20", "Camellia", "Twofish"]
    assert c.gestor.algoritmo.nombre() in {a.nombre() for a in c.algoritmos}  # al azar (D-26)


def test_los_11_servicios_cumplen_su_interfaz():
    c = contenedor()
    nombres = [n for n in vars(c) if n.startswith("servicio_")]
    assert len(nombres) == 11
    for nombre in nombres:
        interfaz = getattr(interfaces, "".join(p.title() for p in nombre.split("_")))
        assert isinstance(getattr(c, nombre), interfaz)


def test_el_correo_sale_de_la_configuracion(settings):
    settings.CORREO_ADMINISTRADOR = "jefe@chibchaweb.co"
    c = contenedor()
    assert c.servicio_comisiones._correo_administrador == "jefe@chibchaweb.co"


def test_api_v1_montada():
    from chibchaweb.web import urls

    assert len(urls.urlpatterns) >= 30


def test_d26_el_gestor_arranca_con_el_algoritmo_de_la_cabecera_si_hay_pendientes(settings, tmp_path):
    from chibchaweb.dominio.respaldo import ArchivoPlano, GestorContingencia
    from config.contenedor import construir_algoritmos, construir_gestor

    algoritmos = construir_algoritmos()
    ruta = tmp_path / "respaldo.log"
    settings.RUTA_RESPALDO = str(ruta)
    previo = GestorContingencia(algoritmos[3], ArchivoPlano(str(ruta)))  # Twofish
    assert previo.respaldar("Ticket.insertar", "{}")
    for _ in range(10):
        assert construir_gestor(algoritmos).algoritmo.nombre() == "Twofish"
    ruta.write_text("", encoding="utf-8")  # sin pendientes: al azar
    assert construir_gestor(algoritmos).algoritmo.nombre() in {a.nombre() for a in algoritmos}


def test_d26_rotar_algoritmo_escoge_otro_y_vuelve_a_cifrar_los_pendientes(settings, tmp_path):
    from config.contenedor import rotar_algoritmo

    settings.RUTA_RESPALDO = str(tmp_path / "respaldo.log")
    contenedor.cache_clear()
    try:
        gestor = contenedor().gestor
        assert gestor.respaldar("Ticket.insertar", "{}")
        for _ in range(8):
            antes = gestor.algoritmo.nombre()
            rotar_algoritmo()
            assert gestor.algoritmo.nombre() != antes
            assert gestor.recuperar_pendientes() == ["Ticket.insertar|{}"]
    finally:
        contenedor.cache_clear()
