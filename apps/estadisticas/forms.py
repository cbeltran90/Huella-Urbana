from datetime import timedelta

from django import forms
from django.utils import timezone

from apps.fichas.models import FichaAnimal
from apps.publicaciones.models import Publicacion

from . import grilla
from .servicios import Periodo

RANGO = "rango"
PREDEFINIDO = "30"
PERIODOS = [
    ("7", "Últimos 7 días"),
    ("30", "Últimos 30 días"),
    ("90", "Últimos 90 días"),
    ("365", "Últimos 12 meses"),
    (RANGO, "Entre dos fechas"),
]
MENSAJE_RANGO_INVALIDO = "Rango de fechas inválido"


class PeriodoForm(forms.Form):
    """El período de los indicadores: uno predefinido o un rango de fechas (CU-33)."""

    predefinido = PREDEFINIDO  # el que vale si no se elige ninguno

    periodo = forms.ChoiceField(label="Período", choices=PERIODOS, required=False)
    desde = forms.DateField(
        label="Desde", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    hasta = forms.DateField(
        label="Hasta", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )

    def clean(self):
        datos = super().clean()
        datos["periodo"] = datos.get("periodo") or self.predefinido
        desde, hasta = datos.get("desde"), datos.get("hasta")
        rango_invalido = datos["periodo"] == RANGO and not (desde and hasta and desde <= hasta)
        if rango_invalido or "periodo" in self.errors:
            self.add_error(None, MENSAJE_RANGO_INVALIDO)
        elif datos["periodo"] != RANGO:
            # Con un período predefinido las fechas no cuentan, aunque hayan quedado mal escritas.
            for campo in ("desde", "hasta"):
                self.errors.pop(campo, None)
        return datos

    def rango(self):
        """El Periodo elegido, con sus dos fechas."""
        datos = self.cleaned_data
        if datos["periodo"] == RANGO:
            return Periodo(datos["desde"], datos["hasta"])
        hoy = timezone.localdate()
        return Periodo(hoy - timedelta(days=int(datos["periodo"]) - 1), hoy)

    def parametros(self):
        """Lo elegido, para que los enlaces conserven el período."""
        datos = self.cleaned_data
        if datos["periodo"] != RANGO:
            return {"periodo": datos["periodo"]}
        return {
            "periodo": RANGO,
            "desde": datos["desde"].isoformat(),
            "hasta": datos["hasta"].isoformat(),
        }


class FichasForm(PeriodoForm):
    """El indicador del que se piden las fichas."""

    tipo = forms.ChoiceField(choices=Publicacion.Tipo.choices, required=False)
    especie = forms.ChoiceField(choices=FichaAnimal.Especie.choices, required=False)
    celda = forms.CharField(required=False)

    def clean_celda(self):
        celda = self.cleaned_data["celda"]
        if celda and grilla.limites(celda) is None:
            raise forms.ValidationError("Ese sector no existe")
        return celda
