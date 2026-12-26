from django import forms

from apps.fichas.forms import CLASE_CAMPO

MAXIMO = 999
MENSAJE_VALOR = f"Ingresá un número entero entre 0 y {MAXIMO}"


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
