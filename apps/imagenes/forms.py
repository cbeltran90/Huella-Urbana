from django import forms

from . import recorte

MAX_FOTOS = 5
TIPOS_DE_IMAGEN = "image/jpeg,image/png,image/webp"


class VariosArchivos(forms.ClearableFileInput):
    allow_multiple_selected = True


class CampoVariosArchivos(forms.FileField):
    """Un campo de archivos que acepta varios."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", VariosArchivos())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        limpiar = super().clean
        archivos = data if isinstance(data, (list, tuple)) else [data]
        return [limpiar(archivo, initial) for archivo in archivos if archivo]


class CampoRecortes(forms.Field):
    """Los recortes cuadrados que eligió el usuario en el selector, uno por foto
    (apps/imagenes/recorte.py). Va oculto y nunca da error: lo que no se entiende queda en None
    y esa miniatura se recorta al centro."""

    widget = forms.HiddenInput

    def __init__(self, **kwargs):
        kwargs.setdefault("required", False)
        super().__init__(**kwargs)

    def to_python(self, value):
        return recorte.leer_varios(value)
