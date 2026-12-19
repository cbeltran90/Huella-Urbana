from django.http import Http404
from django.shortcuts import get_object_or_404, render

from apps.cuentas.decoradores import cuenta_habilitada
from apps.fichas.permisos import es_moderador
from apps.publicaciones.models import Publicacion

from . import reportes
from .forms import ReportarForm


@cuenta_habilitada
def reportar_publicacion(request, pk):
    """Reportar una publicación (CU-44). Quien no inició sesión va primero al ingreso."""
    publicacion = get_object_or_404(
        Publicacion.objects.exclude(estado=Publicacion.Estado.ELIMINADA), pk=pk
    )
    # Los avistamientos silvestres solo existen para su autor y los moderadores.
    if publicacion.tipo == Publicacion.Tipo.SILVESTRE and not (
        publicacion.autor_id == request.user.pk or es_moderador(request.user)
    ):
        raise Http404
    if request.method == "POST":
        form = ReportarForm(request.POST)
        if form.is_valid():
            reportes.reportar(
                request.user,
                publicacion,
                form.cleaned_data["motivo"],
                form.cleaned_data["comentario"],
            )
            return render(request, "moderacion/reporte_enviado.html", {"publicacion": publicacion})
    else:
        form = ReportarForm()
    return render(request, "moderacion/reportar.html", {"form": form, "publicacion": publicacion})
