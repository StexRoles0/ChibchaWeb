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
    assert c.gestor.algoritmo.nombre() == settings.ALGORITMO_CIFRADO


def test_los_11_servicios_cumplen_su_interfaz():
    c = contenedor()
    nombres = [n for n in vars(c) if n.startswith("servicio_")]
    assert len(nombres) == 11
    for nombre in nombres:
        interfaz = getattr(interfaces, "".join(p.title() for p in nombre.split("_")))
        assert isinstance(getattr(c, nombre), interfaz)


def test_el_algoritmo_y_el_correo_salen_de_la_configuracion(settings):
    settings.ALGORITMO_CIFRADO = "Twofish"
    settings.CORREO_ADMINISTRADOR = "jefe@chibchaweb.co"
    c = contenedor()
    assert c.gestor.algoritmo.nombre() == "Twofish"
    assert c.servicio_comisiones._correo_administrador == "jefe@chibchaweb.co"


def test_api_v1_montada():
    from chibchaweb.web import urls

    assert len(urls.urlpatterns) >= 30
