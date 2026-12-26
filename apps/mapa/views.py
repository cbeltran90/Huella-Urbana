from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.cuentas import geo
from apps.publicaciones.models import Publicacion

from . import calor as mapa_de_calor
from . import capas
from .forms import CalorForm
from .models import ComederoBebedero


@require_GET
def mapa(request):
    """Mapa público (CU-19): visitantes incluidos, sin cambios en el sistema."""
    contexto = {
        "leyendas": capas.LEYENDAS,
        "form_calor": CalorForm(),
        "capas_config": {
            "datos_url": reverse("mapa:datos"),
            "calor_url": reverse("mapa:calor"),
            "resumen_url": reverse("mapa:resumen", args=[0]),
            # Las capas que no son de publicaciones tienen su propio resumen.
            "resumenes": {"comederos": reverse("mapa:comedero", args=[0])},
            "leyendas": capas.LEYENDAS,
            "tipos": dict(Publicacion.Tipo.choices + ComederoBebedero.Tipo.choices),
            # El mapa no se puede mover fuera del ejido urbano (RNF6).
            "limites": [
                [geo.LATITUD_MIN, geo.LONGITUD_MIN],
                [geo.LATITUD_MAX, geo.LONGITUD_MAX],
            ],
        },
    }
    return render(request, "mapa/mapa.html", contexto)


@require_GET
def datos(request):
    """Datos públicos del mapa (CU-19): solo lo vigente, con el punto que se puede mostrar."""
    return JsonResponse(capas.geojson(), content_type="application/geo+json")


@require_GET
def resumen(request, pk):
    """Resumen de una publicación del mapa, al tocar su marcador (CU-19)."""
    publicacion = get_object_or_404(capas.vigentes().select_related("ficha"), pk=pk)
    if not request.headers.get("HX-Request"):
        # Abierto directamente, sin el mapa: va al detalle completo.
        return redirect("publicaciones:detalle", pk=pk)
    ficha = publicacion.ficha
    # La foto es de la ficha; un avistamiento sin ficha (una jauría) tiene la suya propia.
    con_fotos = ficha or publicacion
    contexto = {
        "publicacion": publicacion,
        "ficha_publica": ficha is not None and not ficha.es_privada,
        "foto": con_fotos.fotografias.filter(motivo_revision="").first(),
    }
    return render(request, "mapa/_resumen.html", contexto)


@require_GET
def comedero(request, pk):
    """Resumen de un comedero o bebedero, al tocar su marcador (CU-23)."""
    registro = get_object_or_404(ComederoBebedero, pk=pk)
    if not request.headers.get("HX-Request"):
        return redirect("mapa:mapa")
    return render(request, "mapa/_resumen_comedero.html", {"comedero": registro})


@require_GET
def calor(request):
    """Los puntos del mapa de calor para el período elegido (CU-21)."""
    form = CalorForm(request.GET)
    if not form.is_valid():
        return JsonResponse({"error": form.non_field_errors()[0]}, status=400)
    puntos = mapa_de_calor.puntos(form.rango())
    return JsonResponse({"total": sum(total for *_, total in puntos), "puntos": puntos})
