"""Sección de moderación de cuentas: búsqueda e historial de sanciones."""

from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from . import moderacion, servicios
from .decoradores import cuenta_habilitada


def _solo_moderadores(request):
    if not moderacion.puede_moderar(request.user):
        raise Http404


@cuenta_habilitada
def usuarios(request):
    """Busca cuentas por correo o nombre de usuario."""
    _solo_moderadores(request)
    texto = request.GET.get("q", "").strip()
    limite = moderacion.LIMITE_RESULTADOS
    encontrados = list(moderacion.buscar_usuarios(texto)[: limite + 1])
    contexto = {
        "texto": texto,
        "usuarios": encontrados[:limite],
        "hay_mas": len(encontrados) > limite,
    }
    return render(request, "cuentas/moderacion_usuarios.html", contexto)


@cuenta_habilitada
def usuario(request, pk):
    """Datos de la cuenta y su historial de sanciones."""
    _solo_moderadores(request)
    cuenta = get_object_or_404(moderacion.cuentas_moderables(), pk=pk)
    contexto = {
        "cuenta": cuenta,
        "sanciones": moderacion.historial(cuenta),
        "vigente": servicios.sancion_vigente(cuenta),
        "ahora": timezone.now(),
    }
    return render(request, "cuentas/moderacion_usuario.html", contexto)
