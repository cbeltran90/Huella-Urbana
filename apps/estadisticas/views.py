"""Consultar las estadísticas y las fichas detrás de cada indicador (CU-33)."""

from functools import wraps
from urllib.parse import urlencode

from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.cuentas.decoradores import cuenta_habilitada
from apps.fichas.models import FichaAnimal
from apps.publicaciones.models import Publicacion

from . import grilla, servicios
from .forms import FichasForm, PeriodoForm


def consulta_permitida(vista):
    """Solo organizaciones, moderadores y administradores (1A)."""

    @wraps(vista)
    def envuelta(request, *args, **kwargs):
        if not servicios.puede_consultar(request.user):
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return cuenta_habilitada(envuelta)


def _con_barras(filas, enlace=None):
    """Suma a cada fila el ancho de su barra (0 a 100) y el enlace a sus fichas."""
    maximo = max((fila["total"] for fila in filas), default=0)
    for fila in filas:
        fila["ancho"] = round(fila["total"] * 100 / maximo) if maximo else 0
        fila["url"] = enlace(fila["clave"]) if enlace and fila["clave"] and fila["total"] else ""
    return filas


@require_GET
@consulta_permitida
def inicio(request):
    """Los indicadores del período elegido."""
    form = PeriodoForm(request.GET)
    if not form.is_valid():
        return render(request, "estadisticas/inicio.html", {"form": form})
    periodo = form.rango()
    parametros = form.parametros()

    def enlace(filtro):
        return lambda valor: (
            f"{reverse('estadisticas:fichas')}?{urlencode({**parametros, filtro: valor})}"
        )

    tipos = _con_barras(servicios.por_tipo(periodo), enlace("tipo"))
    celdas = servicios.por_celda(periodo)
    maximo = celdas[0]["total"] if celdas else 0
    for celda in celdas:
        celda["nivel"] = grilla.nivel(celda["total"], maximo)
        celda["url"] = enlace("celda")(celda["codigo"])
    reportes = _con_barras(servicios.reportes_por_estado(periodo))
    contexto = {
        "form": form,
        "periodo": periodo,
        "total": sum(fila["total"] for fila in tipos),
        "vigentes": sum(fila["vigentes"] for fila in tipos),
        "cerradas": sum(fila["cerradas"] for fila in tipos),
        "total_reportes": sum(fila["total"] for fila in reportes),
        "tipos": tipos,
        "especies": _con_barras(servicios.por_especie(periodo), enlace("especie")),
        "reportes": reportes,
        "celdas": celdas,
        "niveles": grilla.niveles(maximo),
    }
    return render(request, "estadisticas/inicio.html", contexto)


@require_GET
@consulta_permitida
def fichas(request):
    """Las fichas de las publicaciones de un indicador, sin datos de contacto."""
    form = FichasForm(request.GET)
    if not form.is_valid():
        raise Http404
    periodo = form.rango()
    datos = form.cleaned_data
    encontradas, privadas = servicios.fichas(
        periodo, request.user, tipo=datos["tipo"], especie=datos["especie"], celda=datos["celda"]
    )
    contexto = {
        "periodo": periodo,
        "tipo": dict(Publicacion.Tipo.choices).get(datos["tipo"], ""),
        "especie": dict(FichaAnimal.Especie.choices).get(datos["especie"], ""),
        "celda": datos["celda"],
        "fichas": encontradas,
        "privadas": privadas,
        "volver": f"{reverse('estadisticas:inicio')}?{urlencode(form.parametros())}",
    }
    return render(request, "estadisticas/fichas.html", contexto)
