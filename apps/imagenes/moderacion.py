"""Acciones de moderación sobre las fotografías."""

from apps.fichas.permisos import es_moderador
from apps.moderacion.auditoria import registrar_accion

from .models import Fotografia

MENSAJE_SOLO_MODERADORES = "Solo un moderador o un administrador puede revisar fotografías."


def pendientes():
    """Fotos marcadas (sin animal o duplicadas) que esperan la revisión, de la más vieja a la
    más nueva."""
    return (
        Fotografia.objects.exclude(motivo_revision="")
        .select_related("ficha", "publicacion", "subida_por")
        .order_by("pk")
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
