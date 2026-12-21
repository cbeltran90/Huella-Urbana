"""Quién entra al panel de moderación: moderadores y administradores."""

from functools import wraps

from django.http import Http404

from apps.cuentas.decoradores import cuenta_habilitada
from apps.cuentas.moderacion import puede_moderar


def puede_entrar(usuario):
    """Moderadores y administradores."""
    return puede_moderar(usuario)


def panel_requerido(vista):
    """Para las páginas del panel.

    Un visitante va al ingreso y una cuenta suspendida ve su suspensión (como en
    "cuenta_habilitada"). Cualquier otra cuenta que no modere recibe un 404: el panel no se
    anuncia.
    """

    @wraps(vista)
    def envuelta(request, *args, **kwargs):
        if not puede_entrar(request.user):
            raise Http404
        return vista(request, *args, **kwargs)

    return cuenta_habilitada(envuelta)
