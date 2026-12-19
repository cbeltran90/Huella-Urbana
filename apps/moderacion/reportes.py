"""Reportar una publicación."""

from .models import ReporteModeracion


def reportar(usuario, publicacion, motivo, comentario=""):
    """Deja el reporte pendiente en la cola de moderación y lo devuelve.

    Si la persona ya tenía un reporte pendiente sobre esa publicación, no abre otro: devuelve
    ese mismo.
    """
    reporte, _ = ReporteModeracion.objects.get_or_create(
        publicacion=publicacion,
        reportante=usuario,
        estado=ReporteModeracion.Estado.PENDIENTE,
        defaults={"motivo": motivo, "comentario": comentario},
    )
    return reporte
