"""Cuando se elimina una cuenta, notificaciones borra sus avisos, preferencias y suscripciones."""

from apps.cuentas.eliminacion import al_eliminar_cuenta

from .models import Notificacion, PreferenciaNotificacion, SuscripcionPush


@al_eliminar_cuenta
def borrar_notificaciones(usuario):
    """Paso 6: se borran sus notificaciones, sus preferencias de push y sus dispositivos
    suscriptos (la cuenta se conserva anonimizada, así que el CASCADE no actúa)."""
    Notificacion.objects.filter(usuario=usuario).delete()
    PreferenciaNotificacion.objects.filter(usuario=usuario).delete()
    SuscripcionPush.objects.filter(usuario=usuario).delete()
