"""Publicar, ver y eliminar las búsquedas propias (CU-32)."""

from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.cuentas.decoradores import cuenta_habilitada

from .forms import BusquedaForm
from .models import BusquedaGuardada


def _volver_a_la_lista(hecho):
    return redirect(f"{reverse('busquedas:mis_busquedas')}?hecho={hecho}")


@cuenta_habilitada
def mis_busquedas(request):
    """Las búsquedas del usuario, de la más nueva a la más vieja."""
    contexto = {
        "busquedas": BusquedaGuardada.objects.filter(usuario=request.user),
        "hecho": request.GET.get("hecho"),
    }
    return render(request, "busquedas/mis_busquedas.html", contexto)


@cuenta_habilitada
def publicar(request):
    """Indicar qué animal se busca y guardar la búsqueda."""
    form = BusquedaForm(request.POST or None, instance=BusquedaGuardada(usuario=request.user))
    if request.method == "POST" and form.is_valid():
        form.save()
        return _volver_a_la_lista("publicada")
    return render(request, "busquedas/publicar.html", {"form": form})


@require_POST
@cuenta_habilitada
def eliminar(request, pk):
    """Elimina una búsqueda propia: dejan de llegar sus avisos (1A)."""
    get_object_or_404(BusquedaGuardada, pk=pk, usuario=request.user).delete()
    return _volver_a_la_lista("eliminada")
