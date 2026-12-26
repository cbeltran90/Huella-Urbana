"""Mapa de calor: dónde se concentraron las publicaciones a lo largo del tiempo (CU-21)."""

from collections import Counter

from apps.publicaciones.models import Publicacion

from .capas import CAPAS

# Los mismos tipos que el mapa: la fauna silvestre no se muestra en él.
TIPOS = [tipo for tipos in CAPAS.values() for tipo in tipos]
DECIMALES = 3  # celdas de unos 100 metros


def puntos(periodo=None):
    """Lista de [latitud, longitud, cantidad]. Sin período, todo el histórico.

    Cuenta también las resueltas y las caducadas, pero no las eliminadas por moderación. Los
    puntos cercanos van juntos y sin decir de qué publicaciones son.
    """
    publicaciones = Publicacion.objects.filter(tipo__in=TIPOS).exclude(
        estado=Publicacion.Estado.ELIMINADA
    )
    if periodo is not None:
        publicaciones = publicaciones.filter(
            fecha__date__gte=periodo.desde, fecha__date__lte=periodo.hasta
        )
    cantidades = Counter(
        (round(punto.y, DECIMALES), round(punto.x, DECIMALES))
        for punto in publicaciones.order_by().values_list("ubicacion", flat=True)
    )
    return [[latitud, longitud, total] for (latitud, longitud), total in cantidades.items()]
