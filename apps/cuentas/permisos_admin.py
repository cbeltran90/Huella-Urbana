"""Permisos del admin de Django según el rol de la cuenta: solo entra el administrador.

El moderador trabaja desde el panel de moderación (apps.panel).
"""

from .models import Rol


def es_administrador(request):
    return getattr(request.user, "rol", None) == Rol.ADMINISTRADOR
