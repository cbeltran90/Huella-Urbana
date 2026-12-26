from django import forms

from apps.core.filtros import NoOfensivo
from apps.fichas.forms import CLASE_CAMPO, MENSAJE_TEXTO_OFENSIVO

from .models import BusquedaGuardada

MENSAJE_ESPECIE = "Elegí la especie"


class BusquedaForm(forms.ModelForm):
    """El tipo de animal que se busca: solo la especie es obligatoria."""

    class Meta:
        model = BusquedaGuardada
        fields = ["especie", "tamano", "color"]
        labels = {
            "especie": "Especie",
            "tamano": "Tamaño (opcional)",
            "color": "Color (opcional)",
        }
        error_messages = {"especie": {"required": MENSAJE_ESPECIE}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["color"].validators.append(NoOfensivo(MENSAJE_TEXTO_OFENSIVO))
        for campo in self.fields.values():
            campo.widget.attrs["class"] = CLASE_CAMPO
