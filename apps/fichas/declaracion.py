"""Quien encontró al animal declara que se queda con él."""

from django.db import transaction

from .models import FichaAnimal
from .permisos import tiene_adopcion_registrada
from .servicios import cambiar_estado

MENSAJE_NO_PUEDE = (
    "Solo quien encontró a la mascota o la tiene a su cargo puede declarar que se queda con ella."
)


class DeclaracionNoPermitida(ValueError):
    """No se puede declarar la adopción; el mensaje se puede mostrar tal cual."""


def puede_declarar_adopcion(usuario, ficha):
    """La ficha está sin responsable y el usuario la tiene a su cargo o publicó el hallazgo."""
    from apps.publicaciones.models import Publicacion

    if not usuario.is_authenticated or ficha.estado != FichaAnimal.Estado.SIN_RESPONSABLE:
        return False
    if tiene_adopcion_registrada(ficha):
        return False
    if ficha.cuidador_id == usuario.pk:
        return True
    return (
        ficha.publicaciones.filter(tipo=Publicacion.Tipo.HALLAZGO, autor=usuario)
        .exclude(estado=Publicacion.Estado.ELIMINADA)
        .exists()
    )


@transaction.atomic
def declarar_adopcion_por_hallazgo(ficha, actor):
    """La ficha pasa a "registrado" con 'actor' de responsable y se registra su adopción, sin
    quien la entrega. El hallazgo vigente queda resuelto (sigue vinculado a la ficha).
    Lanza DeclaracionNoPermitida si no puede; en ese caso no cambia nada. Devuelve la Adopcion.
    """
    from apps.adopcion.models import Adopcion
    from apps.publicaciones.models import Publicacion

    actual = FichaAnimal.objects.select_for_update().get(pk=ficha.pk)
    if not puede_declarar_adopcion(actor, actual):
        raise DeclaracionNoPermitida(MENSAJE_NO_PUEDE)
    adopcion = Adopcion.objects.create(ficha=actual, adoptante=actor, entregado_por=None)
    actual.publicaciones.filter(
        tipo=Publicacion.Tipo.HALLAZGO, estado=Publicacion.Estado.VIGENTE
    ).update(estado=Publicacion.Estado.RESUELTA)
    cambiar_estado(
        actual, FichaAnimal.Estado.REGISTRADO, actor=actor, cambios={"responsable": actor}
    )
    ficha.refresh_from_db()
    return adopcion
