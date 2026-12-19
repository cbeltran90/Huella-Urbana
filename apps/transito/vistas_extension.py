"""Extender el plazo de tránsito desde la ficha."""

from django import forms
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.cuentas.decoradores import cuenta_habilitada
from apps.fichas import permisos
from apps.fichas.models import FichaAnimal

from . import extension
from .relevo import alojamiento_abierto


class ExtensionForm(forms.Form):
    fecha = forms.DateField(
        label="Nueva fecha de fin",
        widget=forms.DateInput(attrs={"type": "date", "class": "campo mt-1"}, format="%Y-%m-%d"),
    )


@cuenta_habilitada
def extender_plazo(request, ficha_pk):
    """El hogar elige la nueva fecha de fin; vuelve a la ficha con el aviso."""
    ficha = get_object_or_404(FichaAnimal, pk=ficha_pk)
    if not permisos.puede_ver(request.user, ficha):
        raise Http404
    if not extension.puede_extender(request.user, ficha):
        raise PermissionDenied
    alojamiento = alojamiento_abierto(ficha)
    minima, maxima = extension.fechas_permitidas(alojamiento)
    bloqueo = None
    if extension.hay_elegido(ficha):
        bloqueo = extension.MENSAJE_YA_ELEGIDO
    elif minima > maxima:
        bloqueo = extension.MENSAJE_SIN_MARGEN
    form = ExtensionForm(request.POST or None)
    if request.method == "POST" and bloqueo is None and form.is_valid():
        try:
            extension.extender_plazo(ficha, request.user, form.cleaned_data["fecha"])
        except extension.ExtensionNoPermitida as motivo:
            form.add_error("fecha", str(motivo))
        else:
            return redirect(f"{reverse('fichas:detalle', args=[ficha.pk])}?extendido=1")
    contexto = {
        "ficha": ficha,
        "alojamiento": alojamiento,
        "form": form,
        "bloqueo": bloqueo,
        "minima": minima,
        "maxima": maxima,
    }
    return render(request, "transito/extender_plazo.html", contexto)
