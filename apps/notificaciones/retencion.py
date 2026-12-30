"""Cuánto se conservan las notificaciones leídas (parámetro DIAS_RETENCION_NOTIFICACIONES)."""

from datetime import timedelta

from constance import config
from django.utils import timezone

from .models import Notificacion


def limite_de_retencion(ahora=None):
    """La fecha de creación más antigua que se conserva para una notificación leída."""
    return (ahora or timezone.now()) - timedelta(days=config.DIAS_RETENCION_NOTIFICACIONES)


def borrar_leidas_viejas(ahora=None):
    """Borra las notificaciones leídas creadas antes del límite y devuelve cuántas borró.

    Las no leídas se conservan siempre, aunque sean viejas: la persona todavía no las vio en
    su centro de notificaciones. Se puede correr más de una vez sin problema.
    """
    viejas = Notificacion.objects.filter(leida=True, creada_at__lt=limite_de_retencion(ahora))
    _, por_modelo = viejas.delete()
    return por_modelo.get(Notificacion._meta.label, 0)
