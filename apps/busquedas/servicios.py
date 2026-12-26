"""Avisos a quienes buscan un animal para adoptar (CU-32)."""

import re
import unicodedata

from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar

from .models import BusquedaGuardada


def _palabras(texto):
    """Las palabras del texto, en minúsculas y sin tildes."""
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return set(re.findall(r"\w+", texto))


def _coincide_color(buscado, color):
    """True si el color tiene todas las palabras del buscado, o si no se buscó ninguno."""
    return _palabras(buscado) <= _palabras(color)


def avisar_busquedas(ficha):
    """Notifica a quienes buscan un animal como el de la ficha. Devuelve a cuántos avisó.

    Cada persona recibe un solo aviso, aunque coincidan varias de sus búsquedas. No se avisa
    al responsable de la ficha, a quien la tiene a su cargo ni a quien la adoptó y la devolvió.
    """
    propios = [pk for pk in (ficha.responsable_id, ficha.cuidador_id) if pk]
    busquedas = (
        BusquedaGuardada.objects.filter(especie=ficha.especie, tamano__in=("", ficha.tamano))
        .exclude(usuario__in=propios)
        .exclude(usuario__in=ficha.adopciones.values("adoptante"))
        .select_related("usuario")
    )
    interesados = {
        busqueda.usuario for busqueda in busquedas if _coincide_color(busqueda.color, ficha.color)
    }
    especie = ficha.get_especie_display().lower()
    for usuario in interesados:
        notificar(
            usuario,
            Notificacion.Tipo.COINCIDENCIA_BUSQUEDA,
            "Hay una mascota como la que buscás",
            f"Un {especie} en adopción coincide con tu búsqueda.",
            ficha=ficha,
        )
    return len(interesados)
