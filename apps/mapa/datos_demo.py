"""Comederos y bebederos de ejemplo, para los comandos que cargan datos de prueba."""

from django.contrib.gis.geos import Point

from .models import ComederoBebedero

Tipo = ComederoBebedero.Tipo
COMEDEROS = [
    (Tipo.COMEDERO, "Comedero de ejemplo, junto a la garita del colectivo.", (-68.3065, -54.8045)),
    (Tipo.BEBEDERO, "Bebedero de ejemplo, a la entrada de la plaza.", (-68.3120, -54.8075)),
    (Tipo.AMBOS, "Comedero y bebedero de ejemplo, al lado del playón.", (-68.3200, -54.8130)),
]


def cargar_comederos():
    """Uno de cada tipo. Si ya hay alguno, no hace nada."""
    if ComederoBebedero.objects.exists():
        return
    for tipo, descripcion, punto in COMEDEROS:
        ComederoBebedero.objects.create(
            tipo=tipo, descripcion=descripcion, ubicacion=Point(*punto, srid=4326)
        )
