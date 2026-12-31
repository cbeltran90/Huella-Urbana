from django.contrib.admin.models import CHANGE, LogEntry


def registrar_accion(usuario, objeto, mensaje, accion=CHANGE):
    """Deja constancia de una acción de moderación en el registro de acciones de Django.

    'accion' es ADDITION, CHANGE (la de siempre) o DELETION, de django.contrib.admin.models.
    """
    LogEntry.objects.log_actions(
        user_id=usuario.pk,
        queryset=[objeto],
        action_flag=accion,
        change_message=mensaje,
        single_object=True,
    )
