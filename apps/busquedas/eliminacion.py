"""Cuando se elimina una cuenta, se borran sus búsquedas."""

from apps.cuentas.eliminacion import al_eliminar_cuenta

from .models import BusquedaGuardada


@al_eliminar_cuenta
def borrar_busquedas(usuario):
    """Paso 6: se borran sus búsquedas (la cuenta se conserva anonimizada, así que el CASCADE
    no actúa)."""
    BusquedaGuardada.objects.filter(usuario=usuario).delete()
