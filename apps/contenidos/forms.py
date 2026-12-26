from django import forms
from django.core.validators import RegexValidator

from apps.core.filtros import NoOfensivo
from apps.fichas.forms import CLASE_CAMPO, MENSAJE_TEXTO_OFENSIVO
from apps.publicaciones.forms import MENSAJE_TELEFONO
from apps.publicaciones.telefonos import enlace_whatsapp

from .models import ContactoUtil

MAXIMO = 999
MENSAJE_VALOR = f"Ingresá un número entero entre 0 y {MAXIMO}"

MENSAJE_NOMBRE = "Ingresá el nombre"
MENSAJE_TIPO = "Elegí el tipo"
MENSAJE_URL = "Ingresá una dirección web válida"
MENSAJE_WHATSAPP = "Ingresá un WhatsApp válido, con característica"
MENSAJE_SIN_MEDIOS = "Cargá al menos un sitio web, un teléfono o un WhatsApp"
MEDIOS = ("url", "telefono", "whatsapp")
# Desde tres cifras: el directorio puede tener números como el 103 o el 911.
VALIDAR_TELEFONO = RegexValidator(r"^[0-9+\-() ]{3,30}$", MENSAJE_TELEFONO)


def _cantidad(etiqueta):
    return forms.IntegerField(
        label=etiqueta,
        min_value=0,
        max_value=MAXIMO,
        widget=forms.NumberInput(attrs={"class": CLASE_CAMPO, "inputmode": "numeric"}),
        error_messages=dict.fromkeys(
            ("required", "invalid", "min_value", "max_value"), MENSAJE_VALOR
        ),
    )


class EstadoCanilForm(forms.Form):
    """Las dos cantidades que publica Zoonosis (CU-38)."""

    animales_en_adopcion = _cantidad("Animales en adopción")
    capacidad_recibir = _cantidad("Animales que pueden recibir")


class ContactoForm(forms.ModelForm):
    """Una entrada del directorio: nombre, tipo y al menos un medio de contacto (CU-61)."""

    url = forms.URLField(
        label="Sitio web",
        required=False,
        assume_scheme="https",
        error_messages={"invalid": MENSAJE_URL},
    )

    class Meta:
        model = ContactoUtil
        fields = ["nombre", "tipo", "url", "telefono", "whatsapp"]
        error_messages = {
            "nombre": {"required": MENSAJE_NOMBRE},
            "tipo": {"required": MENSAJE_TIPO, "invalid_choice": MENSAJE_TIPO},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nombre"].validators.append(NoOfensivo(MENSAJE_TEXTO_OFENSIVO))
        self.fields["telefono"].validators.append(VALIDAR_TELEFONO)
        for campo in self.fields.values():
            campo.widget.attrs["class"] = CLASE_CAMPO

    def clean_whatsapp(self):
        whatsapp = self.cleaned_data["whatsapp"]
        if whatsapp and not enlace_whatsapp(whatsapp):
            raise forms.ValidationError(MENSAJE_WHATSAPP)
        return whatsapp

    def clean(self):
        datos = super().clean()
        if not any(datos.get(medio) or medio in self.errors for medio in MEDIOS):
            self.add_error(None, MENSAJE_SIN_MEDIOS)
        return datos
