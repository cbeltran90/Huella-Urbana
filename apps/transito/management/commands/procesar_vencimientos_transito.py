"""Aviso y publicación por vencimiento del plazo de tránsito. Lo ejecuta la tarea diaria."""

from django.core.management.base import BaseCommand

from apps.transito import vencimiento


class Command(BaseCommand):
    help = (
        "Avisa a los hogares cuando se acerca el fin del plazo de tránsito y publica la ficha "
        "en adopción si no lo extendieron. El cron lo ejecuta una vez por día."
    )

    def handle(self, *args, verbosity, **opciones):
        resultado = vencimiento.procesar_vencimientos()
        hubo_algo = resultado.avisados or resultado.publicados or resultado.con_error
        if hubo_algo or verbosity >= 2:
            self.stdout.write(
                f"Vencimientos de tránsito: avisados {resultado.avisados} · "
                f"publicados {resultado.publicados} · con error {resultado.con_error}"
            )
