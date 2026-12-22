"""Listado de publicaciones del panel de moderación. Es solo de consulta: una publicación
indebida se reporta y se resuelve desde Reportes.

Su dirección está en apps.panel.urls.
"""

from django.shortcuts import render

from apps.panel.acceso import panel_requerido

from . import moderacion
from .forms import FiltroPublicacionesForm


@panel_requerido
def publicaciones(request):
    """Publicaciones de todos los tipos y estados, con búsqueda y filtros."""
    form = FiltroPublicacionesForm(request.GET)
    filtros = form.cleaned_data if form.is_valid() else {}
    limite = moderacion.LIMITE_RESULTADOS
    encontradas = list(
        moderacion.buscar_publicaciones(
            filtros.get("q", ""),
            tipo=filtros.get("tipo", ""),
            estado=filtros.get("estado", ""),
        )[: limite + 1]
    )
    contexto = {
        "form": form,
        "publicaciones": encontradas[:limite],
        "hay_mas": len(encontradas) > limite,
    }
    return render(request, "publicaciones/panel_publicaciones.html", contexto)
