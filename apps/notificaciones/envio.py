"""Envío de las notificaciones push pendientes.

"push_enviado_at" marca que el push de la notificación quedó resuelto: enviado, o descartado a
propósito (cuenta suspendida, tipo desactivado por el usuario o sin dispositivos). En los dos
casos la notificación sigue en el centro de avisos.
"""

import json
import logging
from dataclasses import dataclass

import requests
from constance import config
from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from pywebpush import WebPushException, webpush

from apps.cuentas.servicios import esta_suspendido

from .models import Notificacion, SuscripcionPush
from .preferencias import recibe_push

logger = logging.getLogger(__name__)

TANDA = 200  # notificaciones por ejecución, para que cada corrida termine antes de la siguiente
SEGUNDOS_DE_ESPERA = 10  # por cada envío a un dispositivo
TTL = (
    24 * 60 * 60
)  # el servicio de push guarda el aviso hasta un día si el dispositivo está apagado
ESTADOS_SUSCRIPCION_INVALIDA = {404, 410}

ENVIADO, INVALIDA, FALLO = "enviado", "invalida", "fallo"


@dataclass
class Resultado:
    """Cuántas notificaciones se resolvieron en una ejecución, para el registro del cron."""

    enviadas: int = 0
    descartadas: int = 0
    fallidas: int = 0
    suscripciones_borradas: int = 0


def push_configurado():
    """True si están las claves VAPID; sin ellas no se puede enviar nada."""
    return bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY)


def contenido(notificacion):
    """Lo que recibe el service worker: título, mensaje y la página que abre al tocarlo."""
    if notificacion.publicacion_id:
        url = reverse("publicaciones:detalle", args=[notificacion.publicacion_id])
    elif notificacion.ficha_id:
        url = reverse("fichas:detalle", args=[notificacion.ficha_id])
    elif notificacion.contenido_id:
        url = reverse("contenidos:novedad", args=[notificacion.contenido_id])
    else:
        url = reverse("notificaciones:mis_avisos")
    return {"titulo": notificacion.titulo, "mensaje": notificacion.mensaje, "url": url}


def _enviar_a(suscripcion, datos):
    """Manda el push a un dispositivo. Devuelve ENVIADO, INVALIDA o FALLO."""
    try:
        webpush(
            subscription_info={
                "endpoint": suscripcion.endpoint,
                "keys": {"p256dh": suscripcion.clave_p256dh, "auth": suscripcion.clave_auth},
            },
            data=json.dumps(datos, ensure_ascii=False),
            vapid_private_key=settings.VAPID_PRIVATE_KEY,
            # pywebpush completa este diccionario: va uno nuevo en cada envío.
            vapid_claims={"sub": f"mailto:{settings.VAPID_CLAIM_EMAIL}"},
            ttl=TTL,
            timeout=SEGUNDOS_DE_ESPERA,
        )
    except WebPushException as error:
        estado = getattr(error.response, "status_code", None)
        if estado in ESTADOS_SUSCRIPCION_INVALIDA:
            return INVALIDA
        logger.warning("Falló un push (estado %s) para la suscripción %s", estado, suscripcion.pk)
        return FALLO
    except (requests.RequestException, ValueError) as error:
        logger.warning("Falló un push para la suscripción %s: %s", suscripcion.pk, error)
        return FALLO
    return ENVIADO


def _marcar_resuelta(notificacion):
    notificacion.push_enviado_at = timezone.now()
    notificacion.save(update_fields=["push_enviado_at"])


def _procesar(notificacion, resultado):
    usuario = notificacion.usuario
    suscripciones = list(SuscripcionPush.objects.filter(usuario=usuario))
    # 2B (cuenta suspendida), CU-49 3B (tipo desactivado) o sin dispositivos: no se envía.
    if not suscripciones or esta_suspendido(usuario) or not recibe_push(usuario, notificacion.tipo):
        _marcar_resuelta(notificacion)
        resultado.descartadas += 1
        return
    datos = contenido(notificacion)
    estados = set()
    for suscripcion in suscripciones:
        estado = _enviar_a(suscripcion, datos)
        if estado == INVALIDA:
            # Paso 4: el dispositivo ya no existe o se dio de baja.
            suscripcion.delete()
            resultado.suscripciones_borradas += 1
        estados.add(estado)
    if ENVIADO in estados:
        _marcar_resuelta(notificacion)
        resultado.enviadas += 1
    elif FALLO in estados:
        # 2A: queda pendiente para la próxima ejecución.
        notificacion.reintentos += 1
        notificacion.save(update_fields=["reintentos"])
        resultado.fallidas += 1
    else:
        # Todos los dispositivos eran inválidos y se borraron: no queda a quién enviarla.
        _marcar_resuelta(notificacion)
        resultado.descartadas += 1


def enviar_pendientes(limite=TANDA):
    """Envía las notificaciones sin push resuelto, de la más vieja a la más nueva (CU-53).

    Toma las que todavía no llegaron al máximo de reintentos. Las que una ejecución anterior
    está procesando se saltean, así dos corridas superpuestas no mandan el mismo aviso dos
    veces. Sin claves VAPID no envía ni marca nada. Devuelve un Resultado.
    """
    resultado = Resultado()
    if not push_configurado():
        logger.warning("Faltan las claves VAPID: no se envían notificaciones push.")
        return resultado
    with transaction.atomic():
        pendientes = list(
            Notificacion.objects.select_for_update(skip_locked=True, of=("self",))
            .select_related("usuario")
            .filter(
                push_enviado_at__isnull=True,
                reintentos__lt=config.PUSH_REINTENTOS_MAXIMOS,
            )
            .order_by("creada_at", "pk")[:limite]
        )
        for notificacion in pendientes:
            _procesar(notificacion, resultado)
    return resultado
