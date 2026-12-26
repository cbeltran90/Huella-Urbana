"""Cuando se elimina una cuenta, se borran sus favoritos."""

from apps.cuentas.eliminacion import al_eliminar_cuenta

from .models import Favorito


@al_eliminar_cuenta
def borrar_favoritos(usuario):
    """Paso 6: se borran sus favoritos (la cuenta se conserva anonimizada, así que el CASCADE
    no actúa)."""
    Favorito.objects.filter(usuario=usuario).delete()
