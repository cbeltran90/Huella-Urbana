"""Marcar, desmarcar y ver las fichas favoritas (CU-22)."""

from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.cuentas.decoradores import cuenta_habilitada
from apps.fichas.models import FichaAnimal
from apps.fichas.permisos import puede_ver

from . import servicios


@cuenta_habilitada
def mis_favoritas(request):
    """Las fichas que marcó el usuario, de la última a la primera."""
    favoritos = request.user.favoritos.select_related("ficha")
    contexto = {
        "fichas": [f.ficha for f in favoritos if puede_ver(request.user, f.ficha)],
        "hecho": request.GET.get("hecho"),
    }
    return render(request, "favoritos/mis_favoritas.html", contexto)


@require_POST
@cuenta_habilitada
def marcar(request, ficha_pk):
    """Agrega la ficha a los favoritos y vuelve a la ficha."""
    ficha = get_object_or_404(FichaAnimal, pk=ficha_pk)
    if not puede_ver(request.user, ficha):
        raise Http404
    try:
        servicios.marcar(request.user, ficha)
        resultado = "1"
    except servicios.FavoritoNoPermitido:
        resultado = "0"
    return redirect(f"{reverse('fichas:detalle', args=[ficha.pk])}?favorita={resultado}")


@require_POST
@cuenta_habilitada
def desmarcar(request, ficha_pk):
    """Quita la ficha de los favoritos y muestra los que quedan (1A)."""
    servicios.desmarcar(request.user, get_object_or_404(FichaAnimal, pk=ficha_pk))
    return redirect(f"{reverse('favoritos:mis_favoritas')}?hecho=desmarcada")
