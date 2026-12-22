"""Acciones de moderación sobre las fotografías."""

from django.db import transaction

from apps.fichas.permisos import es_moderador
from apps.moderacion.auditoria import registrar_accion

from .models import Fotografia

MENSAJE_SOLO_MODERADORES = "Solo un moderador o un administrador puede revisar fotografías."
MENSAJE_YA_REVISADA = "Esa foto ya fue revisada."
MENSAJE_FOTO_NECESARIA = (
    "No se puede quitar: es la única foto de una publicación vigente de hallazgo o de adopción. "
    "Aprobala o eliminá la publicación."
)
MENSAJE_SIN_PUBLICACIONES = "La foto no aparece en ninguna publicación vigente."


class RevisionNoPermitida(ValueError):
    """No se puede aplicar la decisión sobre la foto; el mensaje se puede mostrar tal cual."""


def _verificar(fotografia, moderador):
    if not es_moderador(moderador):
        raise PermissionError(MENSAJE_SOLO_MODERADORES)
    if not fotografia.motivo_revision:
        raise RevisionNoPermitida(MENSAJE_YA_REVISADA)


def pendientes():
    """Fotos marcadas (sin animal o duplicadas) que esperan la revisión, de la más vieja a la
    más nueva."""
    return (
        Fotografia.objects.exclude(motivo_revision="")
        .select_related("ficha", "publicacion", "subida_por")
        .order_by("pk")
    )


def revisadas():
    """Fotos que un moderador ya revisó y aprobó, de la más nueva a la más vieja.

    Las que se quitaron se borraron, así que no aparecen.
    """
    return (
        Fotografia.objects.filter(motivo_revision="", revisada_por__isnull=False)
        .select_related("ficha", "publicacion", "subida_por", "revisada_por")
        .order_by("-pk")
    )


def publicaciones_vigentes(fotografia):
    """Las publicaciones vigentes donde aparece la foto.

    La foto de una ficha se muestra en todas las publicaciones de esa ficha; la de un
    avistamiento sin ficha, solo en su publicación.
    """
    from apps.publicaciones.models import Publicacion

    if fotografia.publicacion_id is not None:
        publicaciones = Publicacion.objects.filter(pk=fotografia.publicacion_id)
    elif fotografia.ficha_id is not None:
        publicaciones = Publicacion.objects.filter(ficha_id=fotografia.ficha_id)
    else:
        return Publicacion.objects.none()
    return publicaciones.filter(estado=Publicacion.Estado.VIGENTE).order_by("pk")


def marcar_revisada(fotografia, moderador):
    """Un moderador revisa una foto marcada y la aprueba.

    Queda anotado quién la revisó, se quita la marca (así vuelve a mostrarse, porque las
    marcadas se ocultan hasta la revisión) y se deja constancia en el registro de acciones,
    con el motivo de la marca. Devuelve False si la foto no estaba marcada y True si la
    aprobó. Lanza PermissionError si quien la revisa no modera.
    """
    if not es_moderador(moderador):
        raise PermissionError(MENSAJE_SOLO_MODERADORES)
    if not fotografia.motivo_revision:
        return False
    motivo = fotografia.get_motivo_revision_display()
    fotografia.revisada_por = moderador
    fotografia.motivo_revision = ""
    fotografia.save(update_fields=["revisada_por", "motivo_revision"])
    registrar_accion(moderador, fotografia, f"Fotografía revisada y aprobada (marca: {motivo}).")
    return True


def quitar_foto(fotografia, moderador):
    """Borra la foto marcada; sus publicaciones siguen.

    No deja sin fotos a una ficha con una publicación vigente de hallazgo o de adopción: en
    ese caso lanza RevisionNoPermitida y no borra nada.
    """
    from apps.fichas.servicios import FotoNecesaria, quitar_fotografias

    _verificar(fotografia, moderador)
    motivo = fotografia.get_motivo_revision_display()
    with transaction.atomic():
        registrar_accion(moderador, fotografia, f"Fotografía quitada (marca: {motivo}).")
        if fotografia.ficha_id is None:
            fotografia.delete()  # al borrar la fila también se borra el archivo
            return
        try:
            quitar_fotografias(fotografia.ficha, [fotografia.pk])
        except FotoNecesaria as error:
            raise RevisionNoPermitida(MENSAJE_FOTO_NECESARIA) from error


@transaction.atomic
def eliminar_publicaciones(fotografia, moderador):
    """Elimina las publicaciones vigentes donde aparece la foto marcada y borra la foto.

    Devuelve cuántas publicaciones eliminó. Lanza RevisionNoPermitida si no aparece en
    ninguna.
    """
    from apps.publicaciones.moderacion import eliminar_publicacion

    _verificar(fotografia, moderador)
    publicaciones = list(publicaciones_vigentes(fotografia))
    if not publicaciones:
        raise RevisionNoPermitida(MENSAJE_SIN_PUBLICACIONES)
    for publicacion in publicaciones:
        eliminar_publicacion(publicacion, moderador)
    motivo = fotografia.get_motivo_revision_display()
    registrar_accion(
        moderador, fotografia, f"Fotografía quitada al eliminar su publicación (marca: {motivo})."
    )
    fotografia.delete()
    return len(publicaciones)
