# Se ejecuta dentro del contenedor backend: `manage.py shell < evento_respaldado.py`.
# Deja en el archivo de respaldo un evento SolicitudDominio.insertar REAL: simula que la BD cae justo al escribir
# (el ORM falla en `save`) y el mapeador respalda el evento cifrado con el algoritmo indicado (mismo camino que
# usa la API). No toca la BD de negocio.
import os
from unittest import mock

from django.db import OperationalError
from django.db.models import Model
from django.db.models.query import QuerySet

from config.contenedor import contenedor

from chibchaweb.servicio.dto import DatosSolicitudDominio

servicio = contenedor().servicio_contingencia
servicio.cambiar_algoritmo_cifrado(os.environ["E2E_ALGORITMO"])
with (
    mock.patch.object(Model, "save", side_effect=OperationalError("sin BD")),
    mock.patch.object(QuerySet, "update", side_effect=OperationalError("sin BD")),
):
    # El servicio atrapa la ContingenciaActivaError y responde enContingencia=true (202): el evento quedó respaldado.
    resultado = contenedor().servicio_dominios.registrar_solicitud_dominio(
        DatosSolicitudDominio(int(os.environ["E2E_CLIENTE"]), os.environ["E2E_NOMBRE"], ".com")
    )
if resultado.en_contingencia:
    print("RESPALDADO")
