"""Dispositivos donde cada usuario recibe notificaciones push."""

from .models import SuscripcionPush

MENSAJE_DATOS_INVALIDOS = "No pudimos activar los avisos en este dispositivo. Probá de nuevo."


class SuscripcionInvalida(ValueError):
    """Los datos del navegador no sirven para registrar el dispositivo."""


def _texto(valor, maximo):
    """El texto sin espacios de los bordes, o None si no es texto o no tiene largo válido."""
    if not isinstance(valor, str):
        return None
    valor = valor.strip()
    return valor if 0 < len(valor) <= maximo else None


def registrar_suscripcion(usuario, datos):
    """Guarda el dispositivo con lo que entrega el navegador y lo devuelve.

    "datos" es la suscripción del navegador en JSON: {"endpoint": ..., "keys": {"p256dh": ...,
    "auth": ...}}. Si ese endpoint ya estaba registrado (el mismo navegador, quizás con otra
    cuenta), pasa a este usuario con las claves nuevas. Lanza SuscripcionInvalida si faltan
    datos o el endpoint no es https.
    """
    claves = datos.get("keys") if isinstance(datos, dict) else None
    if not isinstance(claves, dict):
        raise SuscripcionInvalida(MENSAJE_DATOS_INVALIDOS)
    endpoint = _texto(datos.get("endpoint"), 1000)
    p256dh = _texto(claves.get("p256dh"), 200)
    auth = _texto(claves.get("auth"), 100)
    if not (endpoint and p256dh and auth) or not endpoint.startswith("https://"):
        raise SuscripcionInvalida(MENSAJE_DATOS_INVALIDOS)
    suscripcion, _ = SuscripcionPush.objects.update_or_create(
        endpoint=endpoint,
        defaults={"usuario": usuario, "clave_p256dh": p256dh, "clave_auth": auth},
    )
    return suscripcion


def quitar_suscripcion(usuario, endpoint):
    """Borra el dispositivo si es de este usuario. Devuelve True si borró alguno."""
    borradas, _ = SuscripcionPush.objects.filter(usuario=usuario, endpoint=endpoint).delete()
    return borradas > 0
