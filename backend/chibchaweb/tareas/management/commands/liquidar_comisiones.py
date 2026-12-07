"""CU-COM-01 y CU-COM-02 (actor Programador de tareas): liquida a los distribuidores pendientes y emite sus cheques.
Cron diario a las 03:00 (D-10)."""

from django.core.management.base import BaseCommand
from django.utils import timezone

from chibchaweb.tareas._comun import ejecutar, exigir_sin_pendientes, fecha_iso
from config.contenedor import contenedor


class Command(BaseCommand):
    help = "Liquida las comisiones de los distribuidores pendientes a la fecha (por defecto, hoy). CU-COM-01."

    def add_arguments(self, parser):
        parser.add_argument("--fecha", type=fecha_iso, help="Fecha de corte AAAA-MM-DD (por defecto, hoy)")

    def handle(self, *args, fecha=None, **opciones):
        fecha = fecha or timezone.localdate()
        exigir_sin_pendientes()
        liquidados = ejecutar(lambda: contenedor().servicio_comisiones.calcular_comision(fecha))
        self.stdout.write(f"liquidar_comisiones {fecha.isoformat()}: {liquidados} distribuidores liquidados")
