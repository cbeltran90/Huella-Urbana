from django import forms

from apps.core.filtros import NoOfensivo
from apps.cuentas import geo
from apps.fichas.forms import CLASE_CAMPO, MENSAJE_TEXTO_OFENSIVO
from apps.imagenes.forms import MAX_FOTOS, TIPOS_DE_IMAGEN, CampoVariosArchivos

from .moderacion import DECLARADAS, SIN_CANAL, SIN_DECLARAR

MAX_DESCRIPCION = 1000
MENSAJE_DESCRIPCION = "Contá qué pasa"
MENSAJE_UBICACION = "Marcá en el mapa dónde pasa"
MENSAJE_FOTOS = "Subí al menos una foto"
MENSAJE_MUCHAS_FOTOS = f"Podés subir hasta {MAX_FOTOS} fotos"
MENSAJE_RANGO_INVALIDO = "Rango de fechas inválido"


class DenunciaForm(forms.Form):
    """Descripción, ubicación exacta y fotos de una denuncia de maltrato."""

    descripcion = forms.CharField(
        label="¿Qué está pasando?",
        max_length=MAX_DESCRIPCION,
        widget=forms.Textarea(attrs={"rows": 4}),
        error_messages={"required": MENSAJE_DESCRIPCION},
    )
    latitud = forms.FloatField(required=False, min_value=-90, max_value=90)
    longitud = forms.FloatField(required=False, min_value=-180, max_value=180)
    fotos = CampoVariosArchivos(label="Fotos", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["descripcion"].validators.append(NoOfensivo(MENSAJE_TEXTO_OFENSIVO))
        self.fields["descripcion"].widget.attrs["class"] = CLASE_CAMPO
        self.fields["fotos"].widget.attrs.update({"accept": TIPOS_DE_IMAGEN, "class": CLASE_CAMPO})

    def clean(self):
        datos = super().clean()
        fotos = datos.get("fotos") or []
        if not fotos and "fotos" not in self.errors:
            self.add_error("fotos", MENSAJE_FOTOS)
        if len(fotos) > MAX_FOTOS:
            self.add_error("fotos", MENSAJE_MUCHAS_FOTOS)
        sin_punto = datos.get("latitud") is None or datos.get("longitud") is None
        if sin_punto and "latitud" not in self.errors:
            self.add_error("latitud", MENSAJE_UBICACION)
        elif not sin_punto and not geo.en_zona(datos["longitud"], datos["latitud"]):
            # La denuncia va al CAV de Ushuaia, que atiende solo en su zona (informe 2.8).
            self.add_error("latitud", geo.MENSAJE_FUERA_DE_ZONA)
        return datos


MAX_CODIGO = 50


class EnvioForm(forms.Form):
    """El código de seguimiento que dio el CAV; es opcional."""

    codigo_seguimiento = forms.CharField(
        label="Código de seguimiento del CAV",
        max_length=MAX_CODIGO,
        required=False,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["codigo_seguimiento"].widget.attrs["class"] = CLASE_CAMPO


class FiltroDenunciasForm(forms.Form):
    """Filtros del historial de denuncias del panel. Todos son opcionales.

    Si "desde" es posterior a "hasta" avisa que el rango es inválido y no filtra por fecha.
    """

    desde = forms.DateField(
        label="Desde", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    hasta = forms.DateField(
        label="Hasta", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    envio = forms.ChoiceField(
        label="Estado de envío",
        required=False,
        choices=[
            ("", "Todas"),
            (DECLARADAS, "Declaradas como enviadas"),
            (SIN_DECLARAR, "Sin declarar"),
            (SIN_CANAL, "Sin canal elegido"),
        ],
    )

    def clean(self):
        datos = super().clean()
        desde, hasta = datos.get("desde"), datos.get("hasta")
        if desde and hasta and desde > hasta:
            self.add_error(None, MENSAJE_RANGO_INVALIDO)
            datos.pop("desde")
            datos.pop("hasta")
        return datos
