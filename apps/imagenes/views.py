"""Revisión de las fotos marcadas, dentro del panel de moderación.

Sus direcciones están en apps.panel.urls.
"""

from django.conf import settings
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.cuentas.decoradores import cuenta_habilitada
from apps.denuncias.servicios import puede_ver
from apps.panel.acceso import panel_requerido

from . import moderacion
from .models import Fotografia

ACCIONES = ("aprobar", "quitar", "eliminar")
LIMITE_REVISADAS = 50


def _cola(request, error=None):
    fotos = [
        {"foto": foto, "publicaciones": list(moderacion.publicaciones_vigentes(foto))}
        for foto in moderacion.pendientes()
    ]
    contexto = {"fotos": fotos, "hecho": request.GET.get("hecho"), "error": error}
    return render(request, "imagenes/revision.html", contexto)


def _revisadas(request):
    encontradas = list(moderacion.revisadas()[: LIMITE_REVISADAS + 1])
    contexto = {
        "revisadas": encontradas[:LIMITE_REVISADAS],
        "hay_mas": len(encontradas) > LIMITE_REVISADAS,
    }
    return render(request, "imagenes/revisadas.html", contexto)


@panel_requerido
def revision(request):
    """La cola de fotos marcadas, cada una con dónde aparece y quién la subió.

    Con "?ver=revisadas" muestra, en cambio, las que ya se aprobaron.
    """
    if request.GET.get("ver") == "revisadas":
        return _revisadas(request)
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


@cuenta_habilitada
def privada(request, pk):
    """La foto de una denuncia: solo su autor, los moderadores y los administradores.

    Django no la lee: le avisa a Caddy qué archivo entregar (X-Accel-Redirect). Quien no puede
    verla recibe 404, igual que la denuncia.
    """
    foto = get_object_or_404(
        Fotografia.objects.select_related("denuncia"), pk=pk, denuncia__isnull=False
    )
    if not puede_ver(request.user, foto.denuncia):
        raise Http404
    if settings.FOTOS_PRIVADAS_CON_CADDY:
        respuesta = HttpResponse()
        respuesta["X-Accel-Redirect"] = f"{settings.MEDIA_URL}{foto.archivo}"
    else:
        try:
            respuesta = FileResponse(default_storage.open(foto.archivo), content_type="image/jpeg")
        except FileNotFoundError:
            raise Http404 from None
    respuesta["Cache-Control"] = "private, no-store"
    return respuesta
