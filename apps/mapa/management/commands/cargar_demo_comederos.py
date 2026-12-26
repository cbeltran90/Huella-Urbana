"""Datos de prueba de los comederos y bebederos: uno de cada tipo.

Son lugares de ejemplo. Se puede correr las veces que haga falta: si ya hay alguno, no hace nada.
"""

from django.core.management.base import BaseCommand

from apps.mapa.datos_demo import cargar_comederos


class Command(BaseCommand):
    help = "Carga un comedero, un bebedero y uno de los dos juntos."

    def handle(self, *args, **opciones):
        cargar_comederos()
        self.stdout.write("Comederos y bebederos en el mapa.")
