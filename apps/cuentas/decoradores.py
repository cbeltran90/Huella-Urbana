"""Decoradores de permisos para las vistas de otros módulos."""

from functools import wraps

from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from . import servicios
from .models import Sancion


def pagina_de_suspension(request, sancion):
    """Cierra la sesión y responde 403 con el motivo y la fecha de fin de la sanción.

    Si la suspensión es permanente, se le ofrece eliminar la cuenta, igual que en el ingreso.
    La usan el control general CerrarSesionSuspendida y el decorador cuenta_habilitada.
    """
    from .views import recordar_para_eliminar  # acá, porque views importa este módulo

    logout(request)
    permanente = sancion.tipo == Sancion.Tipo.PERMANENTE
    if permanente:
        recordar_para_eliminar(request, sancion.usuario_id)
    contexto = {"sancion": sancion, "permanente": permanente}
    return render(request, "cuentas/suspendida.html", contexto, status=403)


def cuenta_habilitada(vista):
    """Para las vistas que publican o registran algo (reemplaza a "login_required").

    Un visitante va al ingreso. Una cuenta suspendida no puede iniciar sesión; si ya tenía la
    sesión abierta cuando la suspendieron, ya la frena el control general
    (apps/cuentas/middleware.py) en cualquier página. Acá se vuelve a revisar por si la vista
    se usa sin ese control (por ejemplo, en un test que lo saque).
    """

    @wraps(vista)
    def envuelta(request, *args, **kwargs):
        sancion = servicios.sancion_vigente(request.user)
        if sancion is not None:
            return pagina_de_suspension(request, sancion)
        return vista(request, *args, **kwargs)

    return login_required(envuelta)
