"""Estado de los caniles de Zoonosis: la consulta pública y su actualización (CU-38)."""

from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.cuentas.decoradores import cuenta_habilitada

from . import caniles
from .forms import EstadoCanilForm


def ver_caniles(request):
    """El último estado publicado; lo ve cualquiera, también sin sesión."""
    contexto = {
        "estado": caniles.estado_actual(),
        "puede_actualizar": caniles.puede_actualizar(request.user),
        "actualizado": request.GET.get("hecho") == "actualizado",
    }
    return render(request, "contenidos/caniles.html", contexto)


@cuenta_habilitada
def actualizar_caniles(request):
    """Zoonosis o un administrador carga las cantidades nuevas; arranca con las actuales."""
    if not caniles.puede_actualizar(request.user):
        raise PermissionDenied
    estado = caniles.estado_actual()
    iniciales = {
        campo: getattr(estado, campo) for campo in EstadoCanilForm.base_fields if estado is not None
    }
    form = EstadoCanilForm(request.POST or None, initial=iniciales)
    if request.method == "POST" and form.is_valid():
        caniles.actualizar(request.user, **form.cleaned_data)
        return redirect(f"{reverse('contenidos:caniles')}?hecho=actualizado")
    return render(request, "contenidos/actualizar_caniles.html", {"form": form})
