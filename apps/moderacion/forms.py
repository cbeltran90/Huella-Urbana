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
