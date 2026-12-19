"""Resolver un reporte de moderación (CU-45)."""

from django.db import transaction
from django.utils import timezone

from apps.cuentas.models import Sancion
from apps.cuentas.servicios import SancionNoPermitida, sancionar, tipo_sugerido
from apps.fichas.permisos import es_moderador
from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar
from apps.publicaciones import moderacion

from .auditoria import registrar_accion
from .models import ReporteModeracion


class ResolucionNoPermitida(Exception):
    """No se puede resolver el reporte. El mensaje está pensado para mostrarse."""


class Medida:
    ADVERTENCIA = "advertencia"
    SUSPENSION = "suspension"  # temporal la primera vez, permanente después (escalada de CU-59)
    PERMANENTE = "permanente"


def _verificar(reporte, moderador):
    if not es_moderador(moderador):
        raise PermissionError("Solo un moderador o un administrador resuelve reportes.")
    if reporte.estado != ReporteModeracion.Estado.PENDIENTE:
        raise ResolucionNoPermitida("Este reporte ya fue resuelto.")


def _cerrar(reporte, moderador, estado, nota, sancion=None):
    reporte.estado = estado
    reporte.resuelto_por = moderador
    reporte.fecha_resolucion = timezone.now()
    reporte.resolucion = nota
    reporte.sancion = sancion
    reporte.save(
        update_fields=["estado", "resuelto_por", "fecha_resolucion", "resolucion", "sancion"]
    )


def descartar_reporte(reporte, moderador, nota=""):
    """Reporte infundado: queda como descartado y la publicación no se toca (3A)."""
    with transaction.atomic():
        _verificar(reporte, moderador)
        _cerrar(reporte, moderador, ReporteModeracion.Estado.DESCARTADO, nota.strip())


@transaction.atomic
def resolver_reporte(reporte, moderador, *, eliminar=False, medida="", motivo=""):
    """El moderador elimina la publicación y/o sanciona a su autor; el reporte queda resuelto.

    Todo o nada: si la sanción no se puede aplicar (por ejemplo, la cuenta ya está suspendida),
    la publicación tampoco se elimina. Lanza ResolucionNoPermitida con un mensaje para mostrar.
    """
    _verificar(reporte, moderador)
    publicacion = reporte.publicacion
    autor = publicacion.autor
    motivo = (motivo or "").strip()
    if not eliminar and not medida:
        raise ResolucionNoPermitida("Elegí al menos una acción o descartá el reporte.")
    if medida and not motivo:
        raise ResolucionNoPermitida("Indicá el motivo de la medida.")
    if medida and autor is None:
        raise ResolucionNoPermitida("La cuenta del autor ya no existe.")

    sancion = None
    if medida in (Medida.SUSPENSION, Medida.PERMANENTE):
        tipo = Sancion.Tipo.PERMANENTE
        if medida == Medida.SUSPENSION:
            tipo = tipo_sugerido(autor)
        try:
            sancion = sancionar(autor, tipo, motivo, moderador)
        except SancionNoPermitida as error:
            raise ResolucionNoPermitida(str(error)) from error
    elif medida == Medida.ADVERTENCIA:
        notificar(autor, Notificacion.Tipo.SISTEMA, "Advertencia de moderación", motivo)
        registrar_accion(moderador, publicacion, f"Advertencia al autor: {motivo}")

    if eliminar and moderacion.eliminar_publicacion(publicacion, moderador) and autor:
        notificar(
            autor,
            Notificacion.Tipo.SISTEMA,
            "Eliminamos una publicación tuya",
            "Un moderador la eliminó tras un reporte. " + motivo,
        )
    _cerrar(reporte, moderador, ReporteModeracion.Estado.RESUELTO, motivo, sancion)
    if eliminar:  # los demás reportes pendientes de esa publicación ya quedaron atendidos
        for otro in reporte.publicacion.reportes.filter(estado=ReporteModeracion.Estado.PENDIENTE):
            _cerrar(otro, moderador, ReporteModeracion.Estado.RESUELTO, "Publicación eliminada.")
    return reporte
