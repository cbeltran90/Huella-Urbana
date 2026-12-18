"""Buscar relevo desde la ficha."""

from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.cuentas.decoradores import cuenta_habilitada
from apps.fichas import permisos
from apps.fichas.models import FichaAnimal

from . import relevo


@cuenta_habilitada
def buscar_relevo(request, ficha_pk):
    """El hogar confirma (y puede marcarla urgente); vuelve a la ficha con el aviso."""
    ficha = get_object_or_404(FichaAnimal, pk=ficha_pk)
    if not permisos.puede_ver(request.user, ficha):
        raise Http404
    if not relevo.puede_buscar_relevo(request.user, ficha):
        raise PermissionDenied
    error = None
    if request.method == "POST":
        try:
            relevo.buscar_relevo(ficha, request.user, urgente=request.POST.get("urgente") == "1")
        except relevo.RelevoNoPermitido as motivo:
            error = str(motivo)
        else:
            return redirect(f"{reverse('fichas:detalle', args=[ficha.pk])}?relevo=1")
    return render(request, "transito/buscar_relevo.html", {"ficha": ficha, "error": error})
