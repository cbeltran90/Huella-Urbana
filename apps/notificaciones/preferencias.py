"""Qué tipos de notificación quiere recibir por push cada usuario."""

from dataclasses import dataclass

from django.db import transaction

from .models import Notificacion, PreferenciaNotificacion

# No se pueden desactivar: siempre se envían por push.
OBLIGATORIAS = frozenset({Notificacion.Tipo.ALERTA_SANITARIA, Notificacion.Tipo.SISTEMA})

MENSAJE_TIPO_INVALIDO = "Elegí tipos de notificación de la lista."


class PreferenciaNoPermitida(ValueError):
    """La preferencia no se puede guardar; el mensaje se puede mostrar."""


@dataclass(frozen=True)
class Preferencia:
    """Un tipo de notificación con su estado para un usuario."""

    tipo: str
    etiqueta: str
    activa: bool
    obligatoria: bool


def preferencias_de(usuario):
    """Todos los tipos de notificación, con su estado actual para el usuario.

    Un tipo sin preferencia guardada está activo. Los obligatorios siempre lo están.
    """
    guardadas = dict(
        PreferenciaNotificacion.objects.filter(usuario=usuario).values_list("tipo", "activa")
    )
    return [
        Preferencia(
            tipo=valor,
            etiqueta=etiqueta,
            activa=valor in OBLIGATORIAS or guardadas.get(valor, True),
            obligatoria=valor in OBLIGATORIAS,
        )
        for valor, etiqueta in Notificacion.Tipo.choices
    ]


def guardar_preferencias(usuario, activas):
    """Guarda qué tipos quiere recibir por push: los de "activas" y ninguno más.

    Los obligatorios no se pueden desactivar: siguen activos aunque falten en "activas" y no
    se guardan. Lanza PreferenciaNoPermitida si llega un tipo que no existe; no guarda nada.
    """
    activas = set(activas)
    if not activas <= set(Notificacion.Tipo.values):
        raise PreferenciaNoPermitida(MENSAJE_TIPO_INVALIDO)
    with transaction.atomic():
        for tipo in Notificacion.Tipo.values:
            if tipo in OBLIGATORIAS:
                continue
            PreferenciaNotificacion.objects.update_or_create(
                usuario=usuario, tipo=tipo, defaults={"activa": tipo in activas}
            )


def recibe_push(usuario, tipo):
    """True si al usuario hay que mandarle por push las notificaciones de este tipo.

    Solo dice si lo quiere; si tiene un dispositivo suscripto lo decide quien envía.
    """
    if tipo in OBLIGATORIAS:
        return True
    return not PreferenciaNotificacion.objects.filter(
        usuario=usuario, tipo=tipo, activa=False
    ).exists()
