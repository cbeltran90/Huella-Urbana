"""Datos de prueba de los comederos y bebederos: uno de cada tipo.

Son lugares de ejemplo. Se puede correr las veces que haga falta: si ya hay alguno, no hace nada.
"""

from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand

from apps.mapa.models import ComederoBebedero

Tipo = ComederoBebedero.Tipo
COMEDEROS = [
    (Tipo.COMEDERO, "Comedero de ejemplo, junto a la garita del colectivo.", (-68.3065, -54.8045)),
    (Tipo.BEBEDERO, "Bebedero de ejemplo, a la entrada de la plaza.", (-68.3120, -54.8075)),
    (Tipo.AMBOS, "Comedero y bebedero de ejemplo, al lado del playón.", (-68.3200, -54.8130)),
]


class Command(BaseCommand):
    help = "Carga un comedero, un bebedero y uno de los dos juntos."

    def handle(self, *args, **opciones):
        if not ComederoBebedero.objects.exists():
            for tipo, descripcion, punto in COMEDEROS:
                ComederoBebedero.objects.create(
                    tipo=tipo, descripcion=descripcion, ubicacion=Point(*punto, srid=4326)
                )
        self.stdout.write("Comederos y bebederos en el mapa.")
