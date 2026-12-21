"""Páginas del panel de moderación sobre cuentas: búsqueda, historial, suspender, levantar,
sanciones vigentes y fichas a cargo de cuentas suspendidas.

Sus direcciones están en apps.panel.urls.
"""

from constance import config
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.panel.acceso import panel_requerido
from apps.transito.servicios import es_hogar_de_transito

from . import moderacion, servicios
from .forms import MAX_MOTIVO_SANCION, FiltroUsuariosForm, SuspenderCuentaForm

PLANTILLA_CUENTA = "cuentas/moderacion_usuario.html"


def _cuenta(pk):
    return get_object_or_404(moderacion.cuentas_moderables(), pk=pk)


def _contexto_cuenta(request, cuenta, *, form=None, error=None):
    vigente = servicios.sancion_vigente(cuenta)
    puede_sancionar = moderacion.puede_sancionar(request.user, cuenta)
    sugerido = servicios.tipo_sugerido(cuenta)
    if form is None and vigente is None and puede_sancionar:
        form = SuspenderCuentaForm(initial={"tipo": sugerido})
    return {
        "cuenta": cuenta,
        "es_hogar": es_hogar_de_transito(cuenta),
        "sanciones": moderacion.historial(cuenta),
        "vigente": vigente,
        "fichas": moderacion.fichas_de_cuentas_suspendidas(cuenta) if vigente else [],
        "ahora": timezone.now(),
        "puede_sancionar": puede_sancionar,
        "form": form,
        "sugerido": sugerido,
        "dias_temporal": config.DIAS_PRIMERA_SUSPENSION,
        "max_motivo": MAX_MOTIVO_SANCION,
        "hecho": request.GET.get("hecho"),
        "error": error,
    }


def _volver(cuenta, hecho):
    return redirect(f"{reverse('panel:usuario', args=[cuenta.pk])}?hecho={hecho}")


@panel_requerido
def usuarios(request):
    """Listado de cuentas con filtros (texto, rol, estado, hogar de tránsito, suspendidas).

    Si algún filtro trae un valor que no existe, se muestran todas las cuentas.
    """
    form = FiltroUsuariosForm(request.GET)
    filtros = form.cleaned_data if form.is_valid() else {}
    limite = moderacion.LIMITE_RESULTADOS
    encontrados = list(
        moderacion.buscar_usuarios(
            filtros.get("q", ""),
            rol=filtros.get("rol", ""),
            estado=filtros.get("estado", ""),
            hogar=filtros.get("hogar", False),
            suspendidas=filtros.get("suspendidas", False),
        )[: limite + 1]
    )
    contexto = {
        "form": form,
        "usuarios": encontrados[:limite],
        "hay_mas": len(encontrados) > limite,
    }
    return render(request, "cuentas/moderacion_usuarios.html", contexto)


@panel_requerido
def usuario(request, pk):
    """Datos de la cuenta, su historial de sanciones y las acciones del moderador."""
    cuenta = _cuenta(pk)
    return render(request, PLANTILLA_CUENTA, _contexto_cuenta(request, cuenta))


@require_POST
@panel_requerido
def suspender(request, pk):
    """Registra la suspensión con el tipo y el motivo que indicó el moderador."""
    cuenta = _cuenta(pk)
    form = SuspenderCuentaForm(request.POST)
    if form.is_valid():
        datos = form.cleaned_data
        try:
            servicios.sancionar(cuenta, datos["tipo"], datos["motivo"], request.user)
        except servicios.SancionNoPermitida as error:
            contexto = _contexto_cuenta(request, cuenta, form=form, error=str(error))
            return render(request, PLANTILLA_CUENTA, contexto)
        return _volver(cuenta, "suspendida")
    return render(request, PLANTILLA_CUENTA, _contexto_cuenta(request, cuenta, form=form))


@require_POST
@panel_requerido
def levantar(request, pk):
    """Levanta la suspensión vigente de la cuenta, incluida la permanente."""
    cuenta = _cuenta(pk)
    vigente = servicios.sancion_vigente(cuenta)
    if vigente is None:
        return redirect("panel:usuario", pk=cuenta.pk)
    try:
        servicios.levantar_sancion(vigente, request.user)
    except servicios.SancionNoPermitida as error:
        return render(
            request, PLANTILLA_CUENTA, _contexto_cuenta(request, cuenta, error=str(error))
        )
    return _volver(cuenta, "levantada")


@panel_requerido
def sanciones(request):
    """Sanciones vigentes, con la cuenta sancionada y hasta cuándo rigen."""
    contexto = {"sanciones": moderacion.sanciones_vigentes()}
    return render(request, "cuentas/moderacion_sanciones.html", contexto)


@panel_requerido
def fichas_suspendidas(request):
    """Fichas a cargo de cuentas suspendidas, que atiende un moderador."""
    contexto = {"fichas": moderacion.fichas_de_cuentas_suspendidas()}
    return render(request, "cuentas/moderacion_fichas.html", contexto)
