"""Acciones de moderación sobre las publicaciones y su consulta en el panel."""

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.fichas.permisos import es_moderador
from apps.moderacion.auditoria import registrar_accion

from .models import Publicacion

MENSAJE_SOLO_MODERADORES = "Solo un moderador o un administrador puede eliminar publicaciones."
LIMITE_RESULTADOS = 50


def buscar_publicaciones(texto="", *, tipo="", estado=""):
    """Publicaciones que coinciden con los filtros, de la más nueva a la más vieja.

    "texto" busca en la descripción, en el nombre del animal y en el correo o nombre de
    usuario del autor. "tipo" y "estado" son valores de Publicacion.Tipo y Publicacion.Estado.
    Cada una lleva cuántos reportes pendientes tiene.
    """
    from apps.moderacion.models import ReporteModeracion

    publicaciones = Publicacion.objects.select_related("autor", "ficha").annotate(
        reportes_pendientes=Count(
            "reportes", filter=Q(reportes__estado=ReporteModeracion.Estado.PENDIENTE)
        )
    )
    texto = (texto or "").strip()
    if texto:
        publicaciones = publicaciones.filter(
            Q(descripcion__icontains=texto)
            | Q(ficha__nombre__icontains=texto)
            | Q(autor__email__icontains=texto)
            | Q(autor__nombre_usuario__icontains=texto)
        )
    if tipo:
        publicaciones = publicaciones.filter(tipo=tipo)
    if estado:
        publicaciones = publicaciones.filter(estado=estado)
    return publicaciones.order_by("-fecha", "-pk")


# Las publicaciones del circuito de adopción: al eliminarlas se ocupa la ficha.
TIPOS_DEL_CIRCUITO = (Publicacion.Tipo.ADOPCION, Publicacion.Tipo.TRANSITO)


@transaction.atomic
def eliminar_publicacion(publicacion, moderador):
    """Baja lógica de una publicación por moderación.

    Queda en estado "eliminada" con su fecha y se deja constancia en el registro de acciones.
    No se borra nada: la ubicación y los datos se conservan. Devuelve False si ya estaba
    eliminada y True si la eliminó. Lanza PermissionError si quien la pide no modera.
    """
    if not es_moderador(moderador):
        raise PermissionError(MENSAJE_SOLO_MODERADORES)
    if publicacion.estado == Publicacion.Estado.ELIMINADA:
        return False
    publicacion.estado = Publicacion.Estado.ELIMINADA
    publicacion.fecha_eliminacion = timezone.now()
    publicacion.save(update_fields=["estado", "fecha_eliminacion"])
    registrar_accion(moderador, publicacion, "Publicación eliminada por moderación.")
    if publicacion.tipo in TIPOS_DEL_CIRCUITO and publicacion.ficha_id:
        _cerrar_la_adopcion(publicacion, moderador)
    return True


def _cerrar_la_adopcion(publicacion, moderador):
    """La publicación eliminada era de adopción o de tránsito; se ocupa la ficha."""
    from apps.fichas import oferta

    resultado = oferta.al_eliminar_la_publicacion(publicacion.ficha, moderador)
    if resultado is None:
        return
    descartadas, volvio = resultado
    circuito = "tránsito" if publicacion.tipo == Publicacion.Tipo.TRANSITO else "adopción"
    destino = "volvió a «registrado»" if volvio else f"sigue en {circuito}"
    registrar_accion(
        moderador,
        publicacion.ficha,
        f"Se eliminó su publicación de {circuito}: la ficha {destino}. "
        f"Postulaciones pendientes descartadas: {descartadas}.",
    )
