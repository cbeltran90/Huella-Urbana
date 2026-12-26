from django import forms
from django.contrib.gis.geos import Point

from apps.core.filtros import NoOfensivo
from apps.fichas.forms import CLASE_CAMPO, MENSAJE_TEXTO_OFENSIVO
from apps.publicaciones.forms import VALIDAR_TELEFONO

from .devolucion import MENSAJE_FALTA_MOTIVO, MOTIVO_MAXIMO

MENSAJE_DESTINO = "Elegí con quién queda"
MENSAJE_QUIEN = "Indicá quién tiene ahora a la mascota"
MENSAJE_TELEFONO = "Indicá un teléfono de contacto"


class ElegirForm(forms.Form):
    """Confirmar la elección; el teléfono va solo en el aviso a la persona elegida (CU-29)."""

    telefono = forms.CharField(
        label="Teléfono para coordinar la entrega",
        required=False,
        max_length=30,
        validators=[VALIDAR_TELEFONO],
        help_text="Opcional. Solo lo ve la persona que elijas.",
    )


class DevolucionForm(forms.Form):
    """El motivo de la devolución y con quién queda la mascota (CU-31).

    'receptor' es quien la entregó, si puede volver a tenerla. Sin él no hay nada que elegir:
    se pide directamente quién la tiene.
    """

    ENTREGO = "entrego"
    OTRA = "otra"

    motivo = forms.CharField(
        label="¿Por qué la devolvés?",
        max_length=MOTIVO_MAXIMO,
        widget=forms.Textarea(attrs={"rows": 3}),
        validators=[NoOfensivo(MENSAJE_TEXTO_OFENSIVO)],
        error_messages={"required": MENSAJE_FALTA_MOTIVO},
    )
    destino = forms.ChoiceField(
        choices=[(ENTREGO, "Quien la entregó"), (OTRA, "Otra persona")],
        error_messages={"required": MENSAJE_DESTINO, "invalid_choice": MENSAJE_DESTINO},
    )
    quien = forms.CharField(
        label="¿Quién la tiene ahora?",
        required=False,
        max_length=60,
        validators=[NoOfensivo(MENSAJE_TEXTO_OFENSIVO)],
    )
    telefono = forms.CharField(
        label="Teléfono de esa persona",
        required=False,
        max_length=30,
        validators=[VALIDAR_TELEFONO],
    )
    latitud = forms.FloatField(required=False, min_value=-90, max_value=90)
    longitud = forms.FloatField(required=False, min_value=-180, max_value=180)

    def __init__(self, *args, receptor, **kwargs):
        super().__init__(*args, **kwargs)
        if receptor is None:
            del self.fields["destino"]
        for nombre in ("motivo", "quien", "telefono"):
            self.fields[nombre].widget.attrs["class"] = CLASE_CAMPO

    def clean(self):
        datos = super().clean()
        destino = datos.get("destino") if "destino" in self.fields else self.OTRA
        if destino == self.OTRA:
            for campo, mensaje in (("quien", MENSAJE_QUIEN), ("telefono", MENSAJE_TELEFONO)):
                if not datos.get(campo) and campo not in self.errors:
                    self.add_error(campo, mensaje)
        else:
            # Lo que haya quedado escrito de otra persona no cuenta.
            for campo in ("quien", "telefono"):
                self.errors.pop(campo, None)
                datos[campo] = ""
        return datos

    def contacto(self):
        """Nombre y teléfono de quien la tiene, o "" si vuelve con quien la entregó."""
        if not self.cleaned_data["quien"]:
            return ""
        return f"{self.cleaned_data['quien']}, {self.cleaned_data['telefono']}"

    def punto(self):
        """El punto marcado en el mapa, o None si no se marcó."""
        latitud = self.cleaned_data.get("latitud")
        longitud = self.cleaned_data.get("longitud")
        if latitud is None or longitud is None:
            return None
        return Point(longitud, latitud, srid=4326)
