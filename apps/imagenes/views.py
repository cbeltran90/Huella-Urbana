"""Revisión de las fotos marcadas por moderadores y administradores."""

from django.http import Http404
from django.shortcuts import render

from apps.cuentas.decoradores import cuenta_habilitada
from apps.fichas.permisos import es_moderador

from . import moderacion


def _solo_moderadores(request):
    if not es_moderador(request.user):
        raise Http404


@cuenta_habilitada
def revision(request):
    """La cola de fotos marcadas, cada una con dónde aparece y quién la subió."""
    _solo_moderadores(request)
    fotos = [
        {"foto": foto, "publicaciones": list(moderacion.publicaciones_vigentes(foto))}
        for foto in moderacion.pendientes()
    ]
    return render(request, "imagenes/revision.html", {"fotos": fotos})
