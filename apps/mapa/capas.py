"""Capas del mapa interactivo."""

from apps.publicaciones import avistamientos
from apps.publicaciones.listados import TIPOS_PERDIDOS
from apps.publicaciones.models import Publicacion

Tipo = Publicacion.Tipo

# Una capa junta los tipos que comparten contenido y regla de vigencia.
# Los comederos se suman cuando existan sus datos. Los avistamientos silvestres no van al mapa.
CAPAS = {
    "perdidos": TIPOS_PERDIDOS,
    "adopcion": (Tipo.ADOPCION, Tipo.TRANSITO),
    "peligrosos": (Tipo.PELIGROSO,),
}
_CAPA_DE = {tipo: capa for capa, tipos in CAPAS.items() for tipo in tipos}

# Cómo se presenta cada capa. La letra distingue los marcadores sin depender del color (RNF19).
LEYENDAS = {
    "perdidos": {"nombre": "Mascotas perdidas", "letra": "P", "color": "bg-red-700"},
    "adopcion": {"nombre": "Adopción y tránsito", "letra": "A", "color": "bg-emerald-700"},
    "peligrosos": {"nombre": "Animales peligrosos", "letra": "!", "color": "bg-amber-700"},
}


def vigentes():
    """Las publicaciones que muestra el mapa: las vigentes de alguna capa, sin los caducados."""
    publicaciones = Publicacion.objects.filter(
        estado=Publicacion.Estado.VIGENTE, tipo__in=list(_CAPA_DE)
    )
    return avistamientos.sin_caducados(publicaciones)


def geojson():
    """Las publicaciones vigentes de todas las capas, como FeatureCollection de GeoJSON."""
    publicaciones = vigentes().values_list("pk", "tipo", "ubicacion")
    return {
        "type": "FeatureCollection",
        "features": [_punto(pk, tipo, ubicacion) for pk, tipo, ubicacion in publicaciones],
    }


def _punto(pk, tipo, ubicacion):
    # GeoJSON va en [longitud, latitud]. Con seis decimales (unos 10 cm) alcanza.
    coordenadas = [round(ubicacion.x, 6), round(ubicacion.y, 6)]
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": coordenadas},
        "properties": {"id": pk, "tipo": tipo, "capa": _CAPA_DE[tipo]},
    }
