"""Páginas del panel de moderación sobre los hogares de tránsito, sus alojamientos y las
postulaciones.
Sus direcciones están en apps.panel.urls.
"""

from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.panel.acceso import panel_requerido

from . import moderacion, niveles, servicios
from .forms import FiltroAlojamientosForm, FiltroHogaresForm, FiltroPostulacionesForm

PLANTILLA_HOGAR = "transito/panel_hogar.html"


def _hogar(pk):
    return get_object_or_404(moderacion.buscar_hogares(), pk=pk)


def _contexto_hogar(perfil, *, error=None, hecho=None):
    puntos = niveles.puntaje(perfil)
    return {
        "perfil": perfil,
        "especies": moderacion.especies_legibles(perfil),
        "disponible": servicios.esta_disponible(perfil),
        "alojamientos": moderacion.alojamientos_abiertos(perfil),
        "puntos": puntos,
        "nivel": niveles.nivel(puntos),
        "error": error,
        "hecho": hecho,
    }


@panel_requerido
def hogares(request):
    """Listado de hogares de tránsito, con búsqueda y filtro por rol."""
    form = FiltroHogaresForm(request.GET)
    filtros = form.cleaned_data if form.is_valid() else {}
    limite = moderacion.LIMITE_RESULTADOS
    encontrados = list(
        moderacion.buscar_hogares(filtros.get("q", ""), estado=filtros.get("estado", ""))[
            : limite + 1
        ]
    )
    contexto = {
        "form": form,
        "hogares": encontrados[:limite],
        "hay_mas": len(encontrados) > limite,
    }
    return render(request, "transito/panel_hogares.html", contexto)


@panel_requerido
def hogar(request, pk):
    """Datos del perfil de tránsito y los animales que el hogar tiene hoy."""
    perfil = _hogar(pk)
    contexto = _contexto_hogar(perfil, hecho=request.GET.get("hecho"))
    return render(request, PLANTILLA_HOGAR, contexto)


@panel_requerido
def retirar_rol(request, pk):
    """Retira el rol de hogar de tránsito, después de pedir confirmación.

    Con GET muestra la confirmación; con POST lo retira. Si el hogar tiene animales a cargo
    no lo permite y vuelve a sus datos con el motivo.
    """
    perfil = _hogar(pk)
    if not perfil.activo:
        return redirect("panel:hogar", pk=perfil.pk)
    if request.method != "POST":
        return render(request, "transito/panel_retirar_rol.html", {"perfil": perfil})
    try:
        servicios.retirar_rol_transito(perfil.usuario, request.user)
    except (servicios.RetiroNoPermitido, servicios.SinPerfilActivo) as error:
        return render(request, PLANTILLA_HOGAR, _contexto_hogar(perfil, error=str(error)))
    return redirect(f"{reverse('panel:hogar', args=[perfil.pk])}?hecho=retirado")


@panel_requerido
def alojamientos(request):
    """Listado de alojamientos, abiertos y cerrados. Es solo de consulta."""
    form = FiltroAlojamientosForm(request.GET)
    filtros = form.cleaned_data if form.is_valid() else {}
    limite = moderacion.LIMITE_RESULTADOS
    encontrados = list(
        moderacion.buscar_alojamientos(
            filtros.get("q", ""),
            estado=filtros.get("estado", ""),
            motivo=filtros.get("motivo", ""),
        )[: limite + 1]
    )
    contexto = {
        "form": form,
        "alojamientos": encontrados[:limite],
        "hay_mas": len(encontrados) > limite,
    }
    return render(request, "transito/panel_alojamientos.html", contexto)


@panel_requerido
def postulaciones(request):
    """Listado de postulaciones de tránsito y de adopción. Es solo de consulta y no muestra
    el canal de contacto, que solo ve quien elige entre los postulantes."""
    form = FiltroPostulacionesForm(request.GET)
    filtros = form.cleaned_data if form.is_valid() else {}
    limite = moderacion.LIMITE_RESULTADOS
    encontradas = list(
        moderacion.buscar_postulaciones(
            filtros.get("q", ""),
            tipo=filtros.get("tipo", ""),
            estado=filtros.get("estado", ""),
        )[: limite + 1]
    )
    contexto = {
        "form": form,
        "postulaciones": encontradas[:limite],
        "hay_mas": len(encontradas) > limite,
    }
    return render(request, "transito/panel_postulaciones.html", contexto)
