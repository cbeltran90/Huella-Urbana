"""Borra las notificaciones leídas más viejas que el plazo de retención. Corre a diario."""

from django.core.management.base import BaseCommand

from apps.notificaciones.retencion import borrar_leidas_viejas


class Command(BaseCommand):
    help = (
        "Borra las notificaciones leídas con más días que DIAS_RETENCION_NOTIFICACIONES "
        "(corre a diario)."
    )

    def handle(self, *args, **opciones):
        borradas = borrar_leidas_viejas()
        self.stdout.write(f"Notificaciones leídas borradas: {borradas}")
