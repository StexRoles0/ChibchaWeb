"""RF-08 (actor Tiempo): renueva las suscripciones vencidas con ``pr_registrar_renovacion``. Cron diario (D-09)."""

from django.core.management.base import BaseCommand
from django.utils import timezone

from chibchaweb.tareas._comun import ejecutar, exigir_sin_pendientes, fecha_iso
from config.contenedor import contenedor


class Command(BaseCommand):
    help = "Renueva las suscripciones activas con fecha de corte menor o igual a la fecha (por defecto, hoy). RF-08."

    def add_arguments(self, parser):
        parser.add_argument("--fecha", type=fecha_iso, help="Fecha de corte AAAA-MM-DD (por defecto, hoy)")

    def handle(self, *args, fecha=None, **opciones):
        fecha = fecha or timezone.localdate()
        exigir_sin_pendientes()
        r = ejecutar(lambda: contenedor().servicio_facturacion.cargar_pago(fecha))
        self.stdout.write(
            f"cargar_pagos {fecha.isoformat()}: {r.procesados} renovaciones procesadas "
            f"(EXITOSO {r.exitosos}, FALLIDO {r.fallidos}, TARJETA_VENCIDA {r.tarjetas_vencidas}); "
            f"{r.errores} con error"
        )
