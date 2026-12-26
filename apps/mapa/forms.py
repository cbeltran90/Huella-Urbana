from django import forms
from django.contrib.gis.geos import Point

from apps.core.filtros import NoOfensivo
from apps.cuentas import geo
from apps.estadisticas.forms import PERIODOS, PeriodoForm
from apps.fichas.forms import CLASE_CAMPO, MENSAJE_TEXTO_OFENSIVO

from .models import ComederoBebedero

MENSAJE_TIPO = "Elegí el tipo"
MENSAJE_DESCRIPCION = "Describí el lugar"
MENSAJE_FALTA_PUNTO = "Marcá el punto en el mapa"
MENSAJE_FUERA_DE_ZONA = "El punto tiene que estar en Ushuaia y alrededores"

TODO = "todo"


class ComederoForm(forms.ModelForm):
    """Tipo, descripción y punto exacto de un comedero o bebedero (CU-23)."""

    latitud = forms.FloatField(required=False)
    longitud = forms.FloatField(required=False)

    class Meta:
        model = ComederoBebedero
        fields = ["tipo", "descripcion"]
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 2})}
        error_messages = {
            "tipo": {"required": MENSAJE_TIPO, "invalid_choice": MENSAJE_TIPO},
            "descripcion": {"required": MENSAJE_DESCRIPCION},
        }

    def __init__(self, *args, instance=None, **kwargs):
        super().__init__(*args, instance=instance, **kwargs)
        if instance is not None:
            # Como texto: la plantilla escribiría el número con coma y el mapa no lo entiende.
            self.initial["latitud"] = str(instance.ubicacion.y)
            self.initial["longitud"] = str(instance.ubicacion.x)
        self.fields["descripcion"].validators.append(NoOfensivo(MENSAJE_TEXTO_OFENSIVO))
        for nombre in ("tipo", "descripcion"):
            self.fields[nombre].widget.attrs["class"] = CLASE_CAMPO

    def clean(self):
        datos = super().clean()
        latitud, longitud = datos.get("latitud"), datos.get("longitud")
        if latitud is None or longitud is None:
            self.errors.pop("longitud", None)
            self.errors.pop("latitud", None)
            self.add_error("latitud", MENSAJE_FALTA_PUNTO)
        elif not geo.en_zona(longitud, latitud):
            self.add_error("latitud", MENSAJE_FUERA_DE_ZONA)
        else:
            self.instance.ubicacion = Point(longitud, latitud, srid=4326)
        return datos


class CalorForm(PeriodoForm):
    """El período del mapa de calor; si no se elige, todo el histórico (CU-21)."""

    predefinido = TODO

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["periodo"].choices = [(TODO, "Todo el histórico"), *PERIODOS]

    def rango(self):
        """El Periodo elegido, o None si es todo el histórico."""
        return None if self.cleaned_data["periodo"] == TODO else super().rango()
