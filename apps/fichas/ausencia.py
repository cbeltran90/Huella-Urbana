"""Declarar la ausencia de responsable: la ficha pasa a adopción y se publica."""

from django.db import transaction

from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar

from .models import FichaAnimal
from .servicios import cambiar_estado


class AusenciaNoAplicable(Exception):
    """La ficha no se puede pasar a adopción sola. El mensaje dice por qué (se puede mostrar)."""


@transaction.atomic
def declarar_ausencia(ficha, actor=None, *, punto=None, contacto=""):
    """La ficha "sin responsable" pasa a "en adopción", queda pública y se publica.

    - Con 'actor' es lo mismo que "solicitar tránsito": le pasa 'punto' y 'contacto'
      y lanza sus mismos errores.
    - Con 'actor=None' la declara el sistema: usa al cuidador como autor y su domicilio
      como ubicación, y le avisa. No hace nada y lanza AusenciaNoAplicable
      si la ficha ya no está sin responsable (así correrlo dos veces no duplica nada), si nadie
      la tiene a cargo o si quien la tiene no registró domicilio.
    Todo ocurre en una transacción: si algo falla, la ficha queda como estaba. Devuelve la ficha.
    """
    from apps.publicaciones import servicios as publicaciones
    from apps.publicaciones import ubicacion
    from apps.transito import solicitud

    if actor is not None:
        solicitud.solicitar_transito(ficha, actor, contacto=contacto, punto=punto)
        return ficha

    actual = FichaAnimal.objects.select_for_update().get(pk=ficha.pk)
    if actual.estado != FichaAnimal.Estado.SIN_RESPONSABLE:
        raise AusenciaNoAplicable("La ficha ya no está sin responsable.")
    cuidador = actual.cuidador
    if cuidador is None:
        raise AusenciaNoAplicable("Nadie la tiene a su cargo: no pasa sola a adopción.")
    if ubicacion.punto_de_domicilio(cuidador) is None:
        raise AusenciaNoAplicable("Quien la tiene a su cargo no tiene domicilio registrado.")
    cambiar_estado(
        actual, FichaAnimal.Estado.EN_ADOPCION, actor=None, cambios={"es_privada": False}
    )
    publicacion = publicaciones.publicar_adopcion_de_ficha(actual, cuidador)
    notificar(
        cuidador,
        Notificacion.Tipo.VENCIMIENTO_PLAZO,
        f"{actual.nombre or 'La mascota'} pasó a adopción",
        "Venció el plazo sin que aparezca su responsable: ya está publicada en adopción.",
        ficha=actual,
        publicacion=publicacion,
    )
    ficha.refresh_from_db()
    return ficha
