"""Registrar un hito sanitario desde la ficha"""

from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.cuentas.decoradores import cuenta_habilitada
from apps.fichas import permisos
from apps.fichas.models import FichaAnimal

from . import hitos


@cuenta_habilitada
@require_POST
def registrar_hito(request, ficha_pk):
    """El hogar marca un hito y vuelve a la ficha con los puntos que sumó (0 si no sumó)."""
    ficha = get_object_or_404(FichaAnimal, pk=ficha_pk)
    if not permisos.puede_ver(request.user, ficha):
        raise Http404
    try:
        movimiento = hitos.registrar_hito(ficha, request.POST.get("tipo", ""), request.user)
    except hitos.HitoNoPermitido:
        raise PermissionDenied from None
    puntos = movimiento.puntos if movimiento else 0
    return redirect(f"{reverse('fichas:detalle', args=[ficha.pk])}?hito={puntos}")
