from django import forms
from django.core.validators import RegexValidator
from django.utils import timezone

from apps.core.filtros import NoOfensivo
from apps.fichas.forms import CLASE_CAMPO, MENSAJE_TEXTO_OFENSIVO
from apps.publicaciones.forms import MENSAJE_TELEFONO
from apps.publicaciones.telefonos import enlace_whatsapp

from .models import ContactoUtil, ContenidoInformativo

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


MENSAJES_CONTENIDO = {
    "tipo": "Elegí si es una novedad o un evento",
    "titulo": "Ingresá el título",
    "descripcion": "Ingresá la descripción",
    "categoria": "Elegí la categoría",
    "organismo_emisor": "Ingresá el organismo emisor",
    "url_fuente": "Ingresá el enlace a la fuente",
    "vigencia_hasta": "Ingresá hasta cuándo está vigente",
}
MENSAJE_FECHA = "Ingresá la fecha y la hora"
MENSAJE_FECHA_PASADA = "La fecha del evento ya pasó"
MENSAJE_LUGAR = "Ingresá el lugar"
MENSAJE_VIGENCIA_PASADA = "La vigencia no puede ser una fecha pasada"
ERRORES_CONTENIDO = {
    campo: {"required": mensaje, "invalid": mensaje, "invalid_choice": mensaje}
    for campo, mensaje in MENSAJES_CONTENIDO.items()
}


class ContenidoForm(forms.ModelForm):
    """Lo que comparten las novedades, los eventos y las alertas."""

    url_fuente = forms.URLField(
        label="Enlace a la fuente",
        max_length=500,
        assume_scheme="https",
        error_messages={"required": MENSAJES_CONTENIDO["url_fuente"], "invalid": MENSAJE_URL},
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre in ("titulo", "descripcion", "organismo_emisor", "lugar_evento"):
            if nombre in self.fields:
                self.fields[nombre].validators.append(NoOfensivo(MENSAJE_TEXTO_OFENSIVO))
        for campo in self.fields.values():
            campo.widget.attrs["class"] = CLASE_CAMPO


class NovedadForm(ContenidoForm):
    """Una novedad o un evento; la fecha y el lugar se piden solo si es un evento (CU-36)."""

    tipo = forms.ChoiceField(
        label="¿Qué vas a publicar?",
        choices=[
            ("", "Elegí una opción"),
            (ContenidoInformativo.Tipo.NOVEDAD, "Una novedad"),
            (ContenidoInformativo.Tipo.EVENTO, "Un evento"),
        ],
        error_messages=ERRORES_CONTENIDO["tipo"],
    )

    class Meta:
        model = ContenidoInformativo
        fields = [
            "tipo",
            "titulo",
            "descripcion",
            "categoria",
            "organismo_emisor",
            "url_fuente",
            "fecha_evento",
            "lugar_evento",
        ]
        labels = {"fecha_evento": "Fecha y hora", "lugar_evento": "Lugar"}
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 5}),
            "fecha_evento": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
        }
        error_messages = {**ERRORES_CONTENIDO, "fecha_evento": {"invalid": MENSAJE_FECHA}}

    def clean(self):
        datos = super().clean()
        if datos.get("tipo") != ContenidoInformativo.Tipo.EVENTO:
            for campo, vacio in (("fecha_evento", None), ("lugar_evento", "")):
                self.errors.pop(campo, None)
                datos[campo] = vacio
            return datos
        fecha = datos.get("fecha_evento")
        if fecha is None and "fecha_evento" not in self.errors:
            self.add_error("fecha_evento", MENSAJE_FECHA)
        elif fecha is not None and fecha < timezone.now():
            self.add_error("fecha_evento", MENSAJE_FECHA_PASADA)
        if not datos.get("lugar_evento") and "lugar_evento" not in self.errors:
            self.add_error("lugar_evento", MENSAJE_LUGAR)
        return datos


class AlertaForm(ContenidoForm):
    """Una alerta sanitaria, con el último día en que se muestra (CU-37)."""

    class Meta:
        model = ContenidoInformativo
        fields = ["titulo", "descripcion", "organismo_emisor", "url_fuente", "vigencia_hasta"]
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 5}),
            "vigencia_hasta": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }
        error_messages = ERRORES_CONTENIDO

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["vigencia_hasta"].required = True

    def clean_vigencia_hasta(self):
        vigencia = self.cleaned_data["vigencia_hasta"]
        if vigencia < timezone.localdate():
            raise forms.ValidationError(MENSAJE_VIGENCIA_PASADA)
        return vigencia
