"""Ciclo de vida de los avistamientos: cierre y caducidad calculada.

La caducidad no es un estado: un avistamiento «vigente» deja de mostrarse en la capa cuando pasa
el plazo (parámetro DIAS_VIGENCIA_AVISTAMIENTO), y se calcula al consultar.
"""

from datetime import timedelta

from constance import config
from django.db.models import Q
from django.utils import timezone

from apps.fichas.permisos import es_moderador

from .models import Publicacion

TIPOS = (Publicacion.Tipo.PELIGROSO, Publicacion.Tipo.SILVESTRE)


def es_avistamiento(publicacion):
    return publicacion.tipo in TIPOS


def limite_de_vigencia(ahora=None):
    """La fecha más antigua que todavía cuenta como vigente para un avistamiento."""
    return (ahora or timezone.now()) - timedelta(days=config.DIAS_VIGENCIA_AVISTAMIENTO)


def esta_caducado(publicacion, ahora=None):
    """Un avistamiento vigente cuyo plazo ya pasó (se calcula, no se guarda)."""
    return (
        es_avistamiento(publicacion)
        and publicacion.estado == Publicacion.Estado.VIGENTE
        and publicacion.fecha < limite_de_vigencia(ahora)
    )


def sin_caducados(publicaciones, ahora=None):
    """Saca de un queryset los avistamientos caducados; el resto no se toca."""
    return publicaciones.filter(~Q(tipo__in=TIPOS) | Q(fecha__gte=limite_de_vigencia(ahora)))


def puede_cerrar(publicacion, usuario):
    """El autor cierra sus avistamientos; un moderador, cualquiera."""
    return bool(
        usuario.is_authenticated
        and es_avistamiento(publicacion)
        and publicacion.estado == Publicacion.Estado.VIGENTE
        and (publicacion.autor_id == usuario.pk or es_moderador(usuario))
    )


def cerrar(publicacion, usuario):
    """Pasa el avistamiento a resuelta con su fecha de cierre.

    No toca la ficha vinculada: un extravío vigente de esa ficha sigue en perdidos.
    Lanza PermissionError si el usuario no puede cerrarlo.
    """
    if not puede_cerrar(publicacion, usuario):
        raise PermissionError("No podés cerrar este avistamiento.")
    publicacion.estado = Publicacion.Estado.RESUELTA
    publicacion.fecha_cierre = timezone.now()
    publicacion.save(update_fields=["estado", "fecha_cierre"])
