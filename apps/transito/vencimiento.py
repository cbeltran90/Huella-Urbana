"""Aviso y publicación por vencimiento del plazo de tránsito (tarea diaria).

Se puede correr más de una vez por día sin duplicar: el aviso se marca en el alojamiento y la
publicación cambia el estado de la ficha. Si un día no corre, al siguiente se pone al día,
porque compara con "faltan N días o menos".
"""

import logging
from dataclasses import dataclass
from datetime import timedelta

from constance import config
from django.db import transaction
from django.utils import timezone

from apps.fichas.models import FichaAnimal
from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar

from . import relevo
from .models import Alojamiento

logger = logging.getLogger(__name__)


@dataclass
class Resultado:
    """Cuántos tránsitos se procesaron en una ejecución, para el registro de la tarea."""

    avisados: int = 0
    publicados: int = 0
    con_error: int = 0


def desde(alojamiento, dias_antes):
    """El día desde el que corresponde: N días antes del fin del plazo, pero nunca antes del
    día siguiente al ingreso (para plazos más cortos que la anticipación)."""
    antes_del_fin = alojamiento.fecha_fin_prevista - timedelta(days=dias_antes)
    return max(antes_del_fin, alojamiento.fecha_ingreso + timedelta(days=1))


def _avisar(alojamiento):
    ficha = alojamiento.ficha
    nombre = ficha.nombre or "la mascota"
    notificar(
        alojamiento.hogar.usuario,
        Notificacion.Tipo.VENCIMIENTO_PLAZO,
        f"Se acerca el fin del tránsito de {nombre}",
        f"El plazo termina el {alojamiento.fecha_fin_prevista:%d/%m/%Y}. "
        "Desde la ficha podés extenderlo o buscar relevo.",
        ficha=ficha,
    )
    alojamiento.aviso_enviado_at = timezone.now()
    alojamiento.save(update_fields=["aviso_enviado_at"])


def procesar_vencimientos(hoy=None):
    """Avisa al hogar y publica la ficha cuando se acerca el fin del plazo de tránsito.

    Solo revisa los alojamientos abiertos con la ficha "en tránsito": si el hogar ya la
    devolvió a adopción, no la toca. Si una ficha falla, lo registra y sigue con las demás.
    """
    hoy = hoy or timezone.localdate()
    resultado = Resultado()
    abiertos = (
        Alojamiento.objects.filter(
            fecha_fin_real__isnull=True, ficha__estado=FichaAnimal.Estado.EN_TRANSITO
        )
        .select_related("ficha", "hogar__usuario")
        .order_by("fecha_fin_prevista", "pk")
    )
    for alojamiento in abiertos:
        if alojamiento.aviso_enviado_at is None and hoy >= desde(
            alojamiento, config.DIAS_AVISO_VENCIMIENTO
        ):
            try:
                with transaction.atomic():
                    _avisar(alojamiento)
            except Exception:
                logger.exception(
                    "No se pudo avisar el vencimiento del alojamiento %s", alojamiento.pk
                )
                resultado.con_error += 1
                continue
            resultado.avisados += 1
        if hoy >= desde(alojamiento, config.DIAS_PUBLICAR_VENCIMIENTO):
            try:
                relevo.buscar_relevo(alojamiento.ficha, None)
            except Exception:
                logger.exception(
                    "No se pudo publicar la ficha %s por vencimiento", alojamiento.ficha_id
                )
                resultado.con_error += 1
                continue
            resultado.publicados += 1
    return resultado
