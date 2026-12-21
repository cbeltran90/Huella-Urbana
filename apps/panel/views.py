"""Páginas propias del panel de moderación."""

from django.shortcuts import render

from .acceso import panel_requerido


@panel_requerido
def inicio(request):
    """Portada del panel."""
    return render(request, "panel/inicio.html")
