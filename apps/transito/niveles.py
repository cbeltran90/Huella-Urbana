"""Puntaje y nivel de un hogar de tránsito.

El puntaje es la suma de los movimientos de puntos del hogar. El nivel no se guarda: sale
del puntaje y de los umbrales configurados, así que cambia solo si cambian los umbrales.
"""

from constance import config
from django.db.models import Sum

from .models import MovimientoPuntos

BRONCE, PLATA, ORO, PLATINO = "Bronce", "Plata", "Oro", "Platino"


def puntaje(perfil):
    """Los puntos acumulados por un hogar (0 si todavía no sumó)."""
    total = MovimientoPuntos.objects.filter(hogar=perfil).aggregate(total=Sum("puntos"))
    return total["total"] or 0


def puntajes(perfiles):
    """Los puntos de varios hogares en una sola consulta: {pk del perfil: puntos}."""
    filas = (
        MovimientoPuntos.objects.filter(hogar__in=perfiles)
        .values("hogar")
        .annotate(total=Sum("puntos"))
    )
    totales = {fila["hogar"]: fila["total"] for fila in filas}
    return {perfil.pk: totales.get(perfil.pk, 0) for perfil in perfiles}


def nivel(puntos):
    """El nivel que corresponde a un puntaje: el más alto cuyo umbral alcanza."""
    umbrales = (
        (config.NIVEL_PLATINO_DESDE, PLATINO),
        (config.NIVEL_ORO_DESDE, ORO),
        (config.NIVEL_PLATA_DESDE, PLATA),
    )
    for umbral, nombre in umbrales:
        if puntos >= umbral:
            return nombre
    return BRONCE
