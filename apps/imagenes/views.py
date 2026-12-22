"""Revisión de las fotos marcadas, dentro del panel de moderación.

Sus direcciones están en apps.panel.urls.
"""

from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.panel.acceso import panel_requerido

from . import moderacion
from .models import Fotografia

ACCIONES = ("aprobar", "quitar", "eliminar")


def _cola(request, error=None):
    fotos = [
        {"foto": foto, "publicaciones": list(moderacion.publicaciones_vigentes(foto))}
        for foto in moderacion.pendientes()
    ]
    contexto = {"fotos": fotos, "hecho": request.GET.get("hecho"), "error": error}
    return render(request, "imagenes/revision.html", contexto)


@panel_requerido
def revision(request):
    """La cola de fotos marcadas, cada una con dónde aparece y quién la subió."""
    return _cola(request)


@require_POST
@panel_requerido
def resolver(request, pk):
    """Aprueba la foto, la quita o elimina las publicaciones donde aparece."""
    accion = request.POST.get("accion")
    if accion not in ACCIONES:
        return redirect("panel:imagenes")
    fotografia = get_object_or_404(Fotografia, pk=pk)
    try:
        if accion == "aprobar":
            if not moderacion.marcar_revisada(fotografia, request.user):
                raise moderacion.RevisionNoPermitida(moderacion.MENSAJE_YA_REVISADA)
        elif accion == "quitar":
            moderacion.quitar_foto(fotografia, request.user)
        else:
            moderacion.eliminar_publicaciones(fotografia, request.user)
    except moderacion.RevisionNoPermitida as error:
        return _cola(request, error=str(error))
    return redirect(f"{reverse('panel:imagenes')}?hecho={accion}")
