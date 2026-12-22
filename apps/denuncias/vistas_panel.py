"""Historial de denuncias en el panel de moderación. Es solo de consulta.

Su dirección está en apps.panel.urls.
"""

from django.shortcuts import render

from apps.panel.acceso import panel_requerido

from . import moderacion
from .forms import FiltroDenunciasForm


@panel_requerido
def denuncias(request):
    """Las denuncias con descripción, ubicación, fotos, canal, envío y código de seguimiento.

    Un filtro con un valor que no sirve se ignora; un rango de fechas invertido se avisa.
    """
    form = FiltroDenunciasForm(request.GET)
    form.is_valid()
    filtros = form.cleaned_data
    limite = moderacion.LIMITE_RESULTADOS
    encontradas = list(
        moderacion.buscar_denuncias(
            desde=filtros.get("desde"),
            hasta=filtros.get("hasta"),
            envio=filtros.get("envio", ""),
        )[: limite + 1]
    )
    contexto = {
        "form": form,
        "denuncias": encontradas[:limite],
        "hay_mas": len(encontradas) > limite,
        "hay_filtros": any(request.GET.get(campo) for campo in ("desde", "hasta", "envio")),
    }
    return render(request, "denuncias/panel_denuncias.html", contexto)
