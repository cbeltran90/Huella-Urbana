"""Páginas propias del panel de moderación."""

from django.shortcuts import render

from . import resumen
from .acceso import panel_requerido


@panel_requerido
def inicio(request):
    """Portada del panel: cuánto hay pendiente en cada sección."""
    return render(request, "panel/inicio.html", {"contadores": resumen.contadores()})
