"""Publicaciones viejas, para que las estadísticas y el mapa de calor tengan qué mostrar.

Son casos ya cerrados, sin ficha ni foto: no aparecen en los listados ni en las capas del mapa.
"""

import random
from datetime import timedelta

from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.cuentas import geo
from apps.fichas.models import FichaAnimal
from apps.publicaciones import avistamientos
from apps.publicaciones.models import Publicacion

from .lugares import LUGARES

CANTIDAD = 150
DIAS = 700
METROS = 150  # alcanza para que no caigan todas en la misma esquina, ni en el agua
DESCRIPCION = "Publicación histórica de ejemplo."  # si ya hay alguna, no se cargan de nuevo

Tipo = Publicacion.Tipo
TIPOS = {Tipo.EXTRAVIO: 40, Tipo.HALLAZGO: 35, Tipo.PELIGROSO: 15, Tipo.SILVESTRE: 10}
# Donde se concentran más casos; el resto de los lugares pesa 1.
ZONAS = {"centro": 8, "calafate": 5, "mision_alta": 6, "malvinas": 4, "los_morros": 4}


def _publicacion(autor, azar):
    lugar = azar.choices(list(LUGARES), [ZONAS.get(clave, 1) for clave in LUGARES])[0]
    base = LUGARES[lugar]
    lon, lat = geo.desplazar(base.lon, base.lat, METROS, azar)
    tipo = azar.choices(list(TIPOS), list(TIPOS.values()))[0]
    # Al cuadrado: hay más casos recientes que viejos.
    fecha = timezone.now() - timedelta(days=1 + (DIAS - 1) * azar.random() ** 2)
    return Publicacion(
        tipo=tipo,
        autor=autor,
        ubicacion=Point(lon, lat, srid=4326),
        descripcion=DESCRIPCION,
        fecha=fecha,
        estado=Publicacion.Estado.RESUELTA,
        especie="" if tipo == Tipo.SILVESTRE else azar.choice(FichaAnimal.Especie.values),
        fecha_cierre=fecha + timedelta(hours=12) if tipo in avistamientos.TIPOS else None,
    )


def cargar_historico(autor):
    """Crea las publicaciones, siempre en los mismos lugares. Devuelve False si ya estaban."""
    if Publicacion.objects.filter(descripcion=DESCRIPCION).exists():
        return False
    azar = random.Random(CANTIDAD)
    Publicacion.objects.bulk_create(_publicacion(autor, azar) for _ in range(CANTIDAD))
    return True
