"""Decoradores de permisos para las vistas de otros módulos."""

from functools import wraps

from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from . import servicios
from .models import Sancion


def cuenta_habilitada(vista):
    """Para las vistas que publican o registran algo (reemplaza a "login_required").

    Un visitante va al ingreso. Una cuenta suspendida no puede iniciar sesión; si ya tenía la
    sesión abierta cuando la suspendieron, acá se la cierra y recibe una página 403 con el
    motivo y la fecha de fin. Si la suspensión es permanente, se le ofrece eliminar la cuenta,
    igual que en el ingreso.
    """

    @wraps(vista)
    def envuelta(request, *args, **kwargs):
        sancion = servicios.sancion_vigente(request.user)
        if sancion is not None:
            from .views import recordar_para_eliminar  # acá, porque views importa este módulo

            logout(request)
            permanente = sancion.tipo == Sancion.Tipo.PERMANENTE
            if permanente:
                recordar_para_eliminar(request, sancion.usuario_id)
            contexto = {"sancion": sancion, "permanente": permanente}
            return render(request, "cuentas/suspendida.html", contexto, status=403)
        return vista(request, *args, **kwargs)

    return login_required(envuelta)
