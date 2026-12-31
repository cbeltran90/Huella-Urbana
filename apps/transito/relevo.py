"""Buscar relevo: el animal en tránsito vuelve a adopción mientras sigue en el hogar."""

import logging

from django.db import transaction

from apps.busquedas import servicios as busquedas
from apps.cuentas.servicios import esta_suspendido
from apps.fichas.models import FichaAnimal
from apps.fichas.permisos import es_moderador
from apps.fichas.servicios import cambiar_estado
from apps.publicaciones import servicios as publicaciones
from apps.publicaciones import ubicacion
from apps.publicaciones import urgente as etiqueta

from .models import Alojamiento

logger = logging.getLogger(__name__)

MENSAJE_NO_PUEDE = (
    "Solo el hogar de tránsito que tiene a la mascota puede buscarle relevo "
    "(o un moderador, si el hogar está suspendido)."
)
MENSAJE_SIN_DOMICILIO = "Para publicar la mascota, quien la tiene a cargo necesita un domicilio."


class RelevoNoPermitido(ValueError):
    """No se puede buscar relevo; el mensaje se puede mostrar."""


def alojamiento_abierto(ficha):
    """El alojamiento en curso de la ficha, o None."""
    return (
        Alojamiento.objects.select_related("hogar__usuario")
        .filter(ficha=ficha, fecha_fin_real__isnull=True)
        .first()
    )


def _actua_por_el_hogar(usuario, hogar):
    """El hogar mismo; si el hogar está suspendido, un moderador hace sus pasos."""
    if esta_suspendido(hogar):
        return es_moderador(usuario)
    return usuario.pk == hogar.pk


def puede_buscar_relevo(usuario, ficha):
    """True si es el hogar que tiene hoy a la mascota en tránsito o, si ese hogar está
    suspendido, un moderador."""
    if not usuario.is_authenticated or ficha.estado != FichaAnimal.Estado.EN_TRANSITO:
        return False
    alojamiento = alojamiento_abierto(ficha)
    if alojamiento is None:
        return False
    return _actua_por_el_hogar(usuario, alojamiento.hogar.usuario)


def avisar_busquedas(ficha):
    """Avisa a quienes guardaron una búsqueda que coincide (CU-32). Devuelve True si pudo.

    Si falla, lo registra y sigue: el relevo (o la publicación) ya está hecho. La usan también
    publicaciones y la devolución de una adopción.
    """
    try:
        busquedas.avisar_busquedas(ficha)
    except Exception:
        logger.exception("Falló el aviso a las búsquedas guardadas de la ficha %s", ficha.pk)
        return False
    return True


def buscar_relevo(ficha, actor, *, urgente=False):
    """La ficha "en tránsito" pasa a "en adopción" y se publica; el animal sigue en el hogar.

    'actor' es el hogar que la tiene (o un moderador, si el hogar está suspendido), o None si
    lo hace el sistema (vencimiento del plazo): en ese caso publica a nombre del hogar y no
    marca urgente. Después de guardar, avisa a las búsquedas guardadas. Lanza
    RelevoNoPermitido si no corresponde; no cambia nada. Devuelve la publicación nueva.
    """
    with transaction.atomic():
        actual = FichaAnimal.objects.select_for_update().get(pk=ficha.pk)
        alojamiento = alojamiento_abierto(actual)
        if actual.estado != FichaAnimal.Estado.EN_TRANSITO or alojamiento is None:
            raise RelevoNoPermitido(MENSAJE_NO_PUEDE)
        hogar = alojamiento.hogar.usuario
        if actor is not None and not _actua_por_el_hogar(actor, hogar):
            raise RelevoNoPermitido(MENSAJE_NO_PUEDE)
        if actual.cuidador is None or ubicacion.punto_de_domicilio(actual.cuidador) is None:
            raise RelevoNoPermitido(MENSAJE_SIN_DOMICILIO)
        cambiar_estado(actual, FichaAnimal.Estado.EN_ADOPCION, actor=actor)
        publicacion = publicaciones.publicar_adopcion_de_ficha(actual, actor or hogar)
        if urgente and actor is not None:
            etiqueta.marcar(publicacion, actor, urgente=True)
        transaction.on_commit(lambda: avisar_busquedas(actual))
    ficha.refresh_from_db()
    return publicacion
