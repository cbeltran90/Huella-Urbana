"""Comederos y bebederos en el panel de moderación (CU-23).

Sus direcciones están en apps.panel.urls.
"""

from django.contrib.admin.models import ADDITION, CHANGE, DELETION
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.moderacion.auditoria import registrar_accion
from apps.panel.acceso import panel_requerido

from .forms import ComederoForm
from .models import ComederoBebedero


def _volver_a_la_lista(hecho):
    return redirect(f"{reverse('panel:comederos')}?hecho={hecho}")


@panel_requerido
def comederos(request):
    """Todos los registros, del último al primero."""
    contexto = {"comederos": ComederoBebedero.objects.all(), "hecho": request.GET.get("hecho")}
    return render(request, "mapa/panel_comederos.html", contexto)


@panel_requerido
def editar_comedero(request, pk=None):
    """Registra uno nuevo o, con "pk", edita el que ya existe."""
    comedero = get_object_or_404(ComederoBebedero, pk=pk) if pk else None
    form = ComederoForm(request.POST if request.method == "POST" else None, instance=comedero)
    if form.is_valid():
        es_nuevo = comedero is None
        if es_nuevo:
            form.instance.registrado_por = request.user
        form.save()
        registrar_accion(
            request.user,
            form.instance,
            "Comedero o bebedero registrado." if es_nuevo else "Comedero o bebedero modificado.",
            ADDITION if es_nuevo else CHANGE,
        )
        return _volver_a_la_lista("guardado")
    contexto = {"form": form, "comedero": comedero}
    return render(request, "mapa/editar_comedero.html", contexto)


@panel_requerido
def eliminar_comedero(request, pk):
    """Elimina un registro: GET pregunta, POST elimina."""
    comedero = get_object_or_404(ComederoBebedero, pk=pk)
    if request.method == "POST":
        registrar_accion(request.user, comedero, "Comedero o bebedero eliminado.", DELETION)
        comedero.delete()
        return _volver_a_la_lista("eliminado")
    return render(request, "mapa/eliminar_comedero.html", {"comedero": comedero})
