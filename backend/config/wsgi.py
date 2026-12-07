"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.1/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_wsgi_application()

# RT04 (D-26 (3)): sincronización automática del respaldo, solo en el proceso que sirve las peticiones.
from django.conf import settings  # noqa: E402

if settings.SINCRONIZACION_AUTOMATICA:
    from config.sincronizacion import iniciar_hilo  # noqa: E402

    iniciar_hilo()
