"""Revisión de las fotos marcadas por moderadores y administradores."""

from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.cuentas.decoradores import cuenta_habilitada
from apps.fichas.permisos import es_moderador

from . import moderacion
from .models import Fotografia

ACCIONES = ("aprobar", "quitar", "eliminar")


def _solo_moderadores(request):
    if not es_moderador(request.user):
        raise Http404


def _cola(request, error=None):
    fotos = [
        {"foto": foto, "publicaciones": list(moderacion.publicaciones_vigentes(foto))}
        for foto in moderacion.pendientes()
    ]
    contexto = {"fotos": fotos, "hecho": request.GET.get("hecho"), "error": error}
    return render(request, "imagenes/revision.html", contexto)


@cuenta_habilitada
def revision(request):
    """La cola de fotos marcadas, cada una con dónde aparece y quién la subió."""
    _solo_moderadores(request)
    return _cola(request)


@require_POST
@cuenta_habilitada
def resolver(request, pk):
    """Aprueba la foto, la quita o elimina las publicaciones donde aparece."""
    _solo_moderadores(request)
    accion = request.POST.get("accion")
    if accion not in ACCIONES:
        return redirect("imagenes:revision")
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
    return redirect(f"{reverse('imagenes:revision')}?hecho={accion}")
