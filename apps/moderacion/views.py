"""Reportar una publicación (para cualquier usuario) y, dentro del panel de moderación, la
cola de reportes y las fusiones de fichas.

Las direcciones del panel están en apps.panel.urls.
"""

from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from apps.cuentas.decoradores import cuenta_habilitada
from apps.fichas.permisos import es_moderador
from apps.panel.acceso import panel_requerido
from apps.publicaciones.models import Publicacion

from . import duplicados, reportes, resolucion
from .forms import FusionarForm, ReportarForm, ResolverReporteForm
from .models import ReporteModeracion, SugerenciaFusion


@cuenta_habilitada
def reportar_publicacion(request, pk):
    """Reportar una publicación (CU-44). Quien no inició sesión va primero al ingreso."""
    publicacion = get_object_or_404(
        Publicacion.objects.exclude(estado=Publicacion.Estado.ELIMINADA), pk=pk
    )
    # Los avistamientos silvestres solo existen para su autor y los moderadores.
    if publicacion.tipo == Publicacion.Tipo.SILVESTRE and not (
        publicacion.autor_id == request.user.pk or es_moderador(request.user)
    ):
        raise Http404
    if request.method == "POST":
        form = ReportarForm(request.POST)
        if form.is_valid():
            reportes.reportar(
                request.user,
                publicacion,
                form.cleaned_data["motivo"],
                form.cleaned_data["comentario"],
            )
            return render(request, "moderacion/reporte_enviado.html", {"publicacion": publicacion})
    else:
        form = ReportarForm()
    return render(request, "moderacion/reportar.html", {"form": form, "publicacion": publicacion})


@panel_requerido
def cola(request):
    """La cola de reportes para moderadores: por defecto, los pendientes (CU-45, paso 1).

    Los pendientes van del más viejo al más nuevo, para atenderlos en orden. Los resueltos y
    los descartados son el historial: del resuelto más recientemente al más viejo.
    """
    estado = request.GET.get("estado", ReporteModeracion.Estado.PENDIENTE)
    reportes_ = ReporteModeracion.objects.select_related(
        "publicacion", "reportante", "resuelto_por"
    )
    if estado in ReporteModeracion.Estado.values:
        reportes_ = reportes_.filter(estado=estado)
    if estado in (ReporteModeracion.Estado.RESUELTO, ReporteModeracion.Estado.DESCARTADO):
        reportes_ = reportes_.order_by("-fecha_resolucion", "-pk")
    contexto = {
        "reportes": reportes_,
        "estado": estado,
        "estados": ReporteModeracion.Estado.choices,
    }
    return render(request, "moderacion/cola.html", contexto)


@panel_requerido
def reporte(request, pk):
    """Un reporte con su publicación, motivo y autor; el moderador lo resuelve (CU-45)."""
    reporte = get_object_or_404(
        ReporteModeracion.objects.select_related("publicacion__autor", "reportante"), pk=pk
    )
    publicacion = reporte.publicacion
    form = ResolverReporteForm()
    if request.method == "POST":
        form = ResolverReporteForm(request.POST)
        try:
            if "descartar" in request.POST:
                resolucion.descartar_reporte(reporte, request.user, request.POST.get("motivo", ""))
                return redirect("panel:reportes")
            if form.is_valid():
                resolucion.resolver_reporte(
                    reporte,
                    request.user,
                    eliminar=form.cleaned_data["eliminar"],
                    medida=form.cleaned_data["medida"],
                    motivo=form.cleaned_data["motivo"],
                )
                return redirect("panel:reportes")
        except resolucion.ResolucionNoPermitida as error:
            form.add_error(None, str(error))
    autor = publicacion.autor
    contexto = {
        "reporte": reporte,
        "publicacion": publicacion,
        "autor": autor,
        "fotos": (publicacion.ficha or publicacion).fotografias.all(),
        "sanciones_previas": autor.sanciones.count() if autor else 0,
        "form": form,
    }
    return render(request, "moderacion/reporte.html", contexto)


@panel_requerido
def fusiones(request):
    """La cola de fichas posiblemente duplicadas."""
    sugerencias = SugerenciaFusion.objects.filter(
        estado=SugerenciaFusion.Estado.PENDIENTE
    ).select_related("ficha_a", "ficha_b")
    return render(request, "moderacion/fusiones.html", {"sugerencias": sugerencias})


def _resumen(ficha):
    publicaciones = ficha.publicaciones.filter(estado="vigente").count()
    return {
        "ficha": ficha,
        "fotos": ficha.fotografias.all()[:2],
        "publicaciones": publicaciones,
        "tramite": duplicados.tiene_tramite(ficha),
    }


@panel_requerido
def fusion(request, pk):
    """Compara las dos fichas; el moderador fusiona o descarta."""
    sugerencia = get_object_or_404(
        SugerenciaFusion.objects.select_related("ficha_a", "ficha_b"), pk=pk
    )
    form = FusionarForm(sugerencia=sugerencia)
    if request.method == "POST":
        form = FusionarForm(request.POST, sugerencia=sugerencia)
        try:
            if "descartar" in request.POST:
                duplicados.descartar(sugerencia, request.user)
                return redirect("panel:fusiones")
            if form.is_valid():
                principal = sugerencia.ficha_a
                if form.cleaned_data["principal"] == str(sugerencia.ficha_b_id):
                    principal = sugerencia.ficha_b
                duplicados.fusionar(sugerencia, request.user, principal)
                return redirect("panel:fusiones")
        except duplicados.SugerenciaNoResoluble as error:
            form.add_error(None, str(error))
    contexto = {
        "sugerencia": sugerencia,
        "izquierda": _resumen(sugerencia.ficha_a),
        "derecha": _resumen(sugerencia.ficha_b),
        "form": form,
    }
    return render(request, "moderacion/fusion.html", contexto)
