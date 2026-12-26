from apps.cuentas.models import EstadoCuenta, Usuario

from .models import Notificacion

POR_TANDA = 500


def notificar(usuario, tipo, titulo, mensaje="", *, ficha=None, publicacion=None):
    """Crea una notificación para un usuario y la devuelve.

    El push lo envía después el cron.
    Lanza ValueError si 'tipo' no es un valor válido de Notificacion.Tipo.

    'usuario' es el destinatario de la notificación.
    'tipo' es uno de los valores de Notificacion.Tipo.
    'ficha' es opcional y puede ser None o una instancia de FichaAnimal.
    'publicacion' es opcional y puede ser None o una instancia de Publicacion.
    """
    if tipo not in Notificacion.Tipo.values:
        raise ValueError(f"Tipo de notificación inválido: {tipo!r}")

    return Notificacion.objects.create(
        usuario=usuario,
        tipo=tipo,
        titulo=titulo,
        mensaje=mensaje,
        ficha=ficha,
        publicacion=publicacion,
    )


def notificar_a_todos(tipo, titulo, mensaje="", *, contenido=None):
    """Crea la misma notificación para cada cuenta activa y devuelve cuántas creó.

    Como en "notificar", el push lo envía después el cron según las preferencias de cada quien.
    """
    if tipo not in Notificacion.Tipo.values:
        raise ValueError(f"Tipo de notificación inválido: {tipo!r}")
    cuentas = Usuario.objects.filter(estado_cuenta=EstadoCuenta.ACTIVA)
    avisos = [
        Notificacion(usuario_id=pk, tipo=tipo, titulo=titulo, mensaje=mensaje, contenido=contenido)
        for pk in cuentas.values_list("pk", flat=True)
    ]
    return len(Notificacion.objects.bulk_create(avisos, batch_size=POR_TANDA))
