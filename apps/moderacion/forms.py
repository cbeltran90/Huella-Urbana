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

    MEDIDAS = [
        ("", "Ninguna"),
        ("advertencia", "Advertencia al autor"),
        ("suspension", "Suspensión (7 días la primera vez; permanente si ya tuvo una)"),
        ("permanente", "Suspensión permanente"),
    ]

    eliminar = forms.BooleanField(label="Eliminar la publicación", required=False)
    medida = forms.ChoiceField(label="Medida sobre el autor", choices=MEDIDAS, required=False)
    motivo = forms.CharField(
        label="Motivo y registro de la resolución",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "class": "campo"}),
    )
