from constance import config
from django import forms

from apps.core.filtros import NoOfensivo

from .models import ReporteModeracion


class ReportarForm(forms.Form):
    """Motivo del reporte y, si quiere, un comentario (con filtro de contenido ofensivo)."""

    motivo = forms.ChoiceField(
        label="Motivo", choices=ReporteModeracion.Motivo.choices, widget=forms.RadioSelect
    )
    comentario = forms.CharField(
        label="Comentario (opcional)",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "class": "campo"}),
        validators=[NoOfensivo("Texto ofensivo")],
    )

    def clean(self):
        datos = super().clean()
        if datos.get("motivo") == ReporteModeracion.Motivo.OTRO and not datos.get("comentario"):
            self.add_error("comentario", "Contanos brevemente el motivo.")
        return datos


class ResolverReporteForm(forms.Form):
    """Lo que decide el moderador sobre un reporte (CU-45, paso 4)."""

    eliminar = forms.BooleanField(label="Eliminar la publicación", required=False)
    medida = forms.ChoiceField(label="Medida sobre el autor", choices=[], required=False)
    motivo = forms.CharField(
        label="Motivo y registro de la resolución",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "class": "campo"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        dias = config.DIAS_PRIMERA_SUSPENSION  # la duración la fija el parámetro, no este texto
        self.fields["medida"].choices = [
            ("", "Ninguna"),
            ("suspension", f"Suspensión ({dias} días la primera vez; permanente si ya tuvo una)"),
            ("permanente", "Suspensión permanente"),
        ]


class FusionarForm(forms.Form):
    """El moderador elige cuál de las dos fichas se conserva."""

    principal = forms.ChoiceField(label="Ficha principal", widget=forms.RadioSelect, choices=[])

    def __init__(self, *args, sugerencia=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["principal"].choices = [
            (str(sugerencia.ficha_a_id), "Conservar la ficha de la izquierda"),
            (str(sugerencia.ficha_b_id), "Conservar la ficha de la derecha"),
        ]
