"""RF-09 (actor Tiempo): liquida las comisiones de un mes con ``pr_calcular_comisiones``. Cron el día 1 (D-09)."""

from django.core.management.base import BaseCommand
from django.utils import timezone

from chibchaweb.tareas._comun import ejecutar, exigir_sin_pendientes
from config.contenedor import contenedor


def mes_anterior() -> str:
    """``AAAA-MM`` del mes anterior al de hoy."""
    primero = timezone.localdate().replace(day=1)
    anio, mes = (primero.year - 1, 12) if primero.month == 1 else (primero.year, primero.month - 1)
    return f"{anio:04d}-{mes:02d}"


class Command(BaseCommand):
    help = "Calcula las comisiones de todos los distribuidores del mes AAAA-MM (por defecto, el mes anterior). RF-09."

    def add_arguments(self, parser):
        parser.add_argument("--mes", help="Mes a liquidar, AAAA-MM (por defecto, el mes anterior)")

    def handle(self, *args, mes=None, **opciones):
        mes = mes or mes_anterior()
        exigir_sin_pendientes()
        r = ejecutar(lambda: contenedor().servicio_comisiones.calcular_comisiones(mes))
        self.stdout.write(f"calcular_comisiones {r.mes}: {r.liquidadas} comisiones liquidadas")
