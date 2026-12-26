"""Estado de los caniles de Zoonosis: actualizarlo y consultarlo (CU-38)."""

from apps.cuentas.models import Rol

from .models import EstadoCanil

MENSAJE_NO_PUEDE = "Solo Zoonosis o un administrador puede actualizar el estado de los caniles."


class ActualizacionNoPermitida(ValueError):
    """La persona no puede actualizar los caniles; el mensaje se puede mostrar."""


def puede_actualizar(usuario):
    """La cuenta de Zoonosis o un administrador."""
    return usuario.is_authenticated and (usuario.es_zoonosis or usuario.rol == Rol.ADMINISTRADOR)


def estado_actual():
    """La última actualización, o None si todavía no hay ninguna."""
    return EstadoCanil.objects.first()


def actualizar(usuario, *, animales_en_adopcion, capacidad_recibir):
    """Guarda y publica el estado nuevo; los anteriores quedan como historial."""
    if not puede_actualizar(usuario):
        raise ActualizacionNoPermitida(MENSAJE_NO_PUEDE)
    return EstadoCanil.objects.create(
        actualizado_por=usuario,
        animales_en_adopcion=animales_en_adopcion,
        capacidad_recibir=capacidad_recibir,
    )
