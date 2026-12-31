from django import forms
from django.core.validators import RegexValidator

from apps.core.filtros import NoOfensivo
from apps.cuentas import geo
from apps.fichas import oferta
from apps.fichas.forms import (
    CLASE_CAMPO,
    CLASE_CASILLA,
    MENSAJE_EDAD,
    MENSAJE_TEXTO_OFENSIVO,
    FichaForm,
)
from apps.fichas.models import FichaAnimal
from apps.fichas.servicios import CAMPOS_EDITABLES
from apps.imagenes.forms import MAX_FOTOS, CampoRecortes, CampoVariosArchivos

from .models import Publicacion

MENSAJE_ESPECIE = "Elegí la especie"
MENSAJE_FOTO = "Subí una foto de la mascota"
MENSAJE_UBICACION = "Indicá tu ubicación en el mapa o con el GPS"

CAMPOS_ANIMAL = ("nombre", "especie", "tamano", "raza", "color")
# El largo es el de la ficha: si el formulario deja más, la ficha no lo puede guardar.
LARGO_RAZA = FichaAnimal._meta.get_field("raza").max_length
LARGO_COLOR = FichaAnimal._meta.get_field("color").max_length
_PASO_DE_CAMPO = {
    "ficha": 1,
    "foto": 2,
    "latitud": 3,
    "longitud": 3,
    "nombre": 4,
    "especie": 4,
    "tamano": 4,
    "raza": 4,
    "color": 4,
    "estado_aparente": 4,
    "descripcion": 4,
}


class ExtravioForm(forms.Form):
    """Los datos Publicar extravío, en una sola página por pasos."""

    ficha = forms.ModelChoiceField(
        label="Tu mascota",
        queryset=FichaAnimal.objects.none(),
        required=False,
        empty_label="Cargar una mascota nueva",
    )
    foto = forms.FileField(label="Foto", required=False)
    recortes = CampoRecortes()
    latitud = forms.FloatField(required=False, min_value=-90, max_value=90)
    longitud = forms.FloatField(required=False, min_value=-180, max_value=180)
    nombre = forms.CharField(label="Nombre (opcional)", max_length=100, required=False)
    especie = forms.ChoiceField(
        label="Especie",
        choices=[("", "---------"), *FichaAnimal.Especie.choices],
        required=False,
    )
    tamano = forms.ChoiceField(
        label="Tamaño",
        choices=[("", "---------"), *FichaAnimal.Tamano.choices],
        required=False,
    )
    raza = forms.CharField(label="Raza", max_length=LARGO_RAZA, required=False)
    color = forms.CharField(label="Color", max_length=LARGO_COLOR, required=False)
    estado_aparente = forms.CharField(label="Estado aparente", max_length=100, required=False)
    descripcion = forms.CharField(
        label="Descripción",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    # Lo que revisa el navegador antes de pasar de paso (static/js/pasos.js). El servidor lo
    # vuelve a revisar al publicar (clean).
    MENSAJES_DE_PASO = {"foto": MENSAJE_FOTO, "ubicacion": MENSAJE_UBICACION}

    def __init__(self, *args, usuario, tiene_domicilio, **kwargs):
        super().__init__(*args, **kwargs)
        self.tiene_domicilio = tiene_domicilio
        self.fields["especie"].widget.attrs["data-requerido"] = MENSAJE_ESPECIE
        self.fields["ficha"].queryset = FichaAnimal.objects.filter(
            responsable=usuario, fusionada_en__isnull=True
        )
        for nombre in ("nombre", "raza", "color", "estado_aparente", "descripcion"):
            self.fields[nombre].validators.append(NoOfensivo(MENSAJE_TEXTO_OFENSIVO))
        for campo in self.fields.values():
            campo.widget.attrs["class"] = CLASE_CAMPO
        # Alpine: al elegir una ficha se ocultan los datos del animal nuevo.
        self.fields["ficha"].widget.attrs["x-on:change"] = "conFicha = $event.target.value !== ''"

    def clean(self):
        datos = super().clean()
        if datos.get("ficha") and oferta.esta_en_adopcion(datos["ficha"]):
            self.add_error("ficha", oferta.MENSAJE_EXTRAVIO_EN_ADOPCION)
        elif datos.get("ficha") and oferta.tiene_extravio_abierto(datos["ficha"]):
            self.add_error("ficha", oferta.MENSAJE_YA_TIENE_EXTRAVIO)
        if not datos.get("ficha"):
            if not datos.get("especie") and "especie" not in self.errors:
                self.add_error("especie", MENSAJE_ESPECIE)
            if not datos.get("foto"):
                self.add_error("foto", MENSAJE_FOTO)
        sin_punto = datos.get("latitud") is None or datos.get("longitud") is None
        if not self.tiene_domicilio and sin_punto and "latitud" not in self.errors:
            self.add_error("latitud", MENSAJE_UBICACION)
        return datos

    def datos_animal(self):
        return {campo: self.cleaned_data[campo] for campo in CAMPOS_ANIMAL}

    def paso_con_error(self):
        """El paso del asistente donde hay que volver para corregir; el último si no hay error."""
        pasos = [_PASO_DE_CAMPO.get(campo, 5) for campo in self.errors]
        return min(pasos, default=5)


MENSAJE_UBICACION_HALLAZGO = "Indicá dónde lo encontraste en el mapa o con el GPS"

_PASO_HALLAZGO = {
    "foto": 1,
    "latitud": 2,
    "longitud": 2,
    "especie": 3,
    "tamano": 3,
    "raza": 3,
    "color": 3,
    "estado_aparente": 3,
    "descripcion": 3,
}


class HallazgoForm(forms.Form):
    """Los datos del asistente de "Publicar hallazgo"."""

    foto = forms.FileField(label="Foto", required=False)
    recortes = CampoRecortes()
    latitud = forms.FloatField(required=False, min_value=-90, max_value=90)
    longitud = forms.FloatField(required=False, min_value=-180, max_value=180)
    especie = forms.ChoiceField(
        label="Especie",
        choices=[("", "---------"), *FichaAnimal.Especie.choices],
        required=False,
    )
    tamano = forms.ChoiceField(
        label="Tamaño",
        choices=[("", "---------"), *FichaAnimal.Tamano.choices],
        required=False,
    )
    raza = forms.CharField(label="Raza", max_length=LARGO_RAZA, required=False)
    color = forms.CharField(label="Color", max_length=LARGO_COLOR, required=False)
    estado_aparente = forms.CharField(label="Estado aparente", max_length=100, required=False)
    descripcion = forms.CharField(
        label="Descripción",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    tiene_consigo = forms.BooleanField(label="Tengo a la mascota conmigo", required=False)

    # Lo que revisa el navegador antes de pasar de paso (static/js/pasos.js). El servidor lo
    # vuelve a revisar al publicar (clean).
    MENSAJES_DE_PASO = {"foto": MENSAJE_FOTO, "ubicacion": MENSAJE_UBICACION_HALLAZGO}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["especie"].widget.attrs["data-requerido"] = MENSAJE_ESPECIE
        for nombre in ("raza", "color", "estado_aparente", "descripcion"):
            self.fields[nombre].validators.append(NoOfensivo(MENSAJE_TEXTO_OFENSIVO))
        for nombre, campo in self.fields.items():
            campo.widget.attrs["class"] = (
                CLASE_CASILLA if nombre == "tiene_consigo" else CLASE_CAMPO
            )

    def clean(self):
        datos = super().clean()
        if not datos.get("foto"):
            self.add_error("foto", MENSAJE_FOTO)
        if not datos.get("especie") and "especie" not in self.errors:
            self.add_error("especie", MENSAJE_ESPECIE)
        sin_punto = datos.get("latitud") is None or datos.get("longitud") is None
        if sin_punto and "latitud" not in self.errors:
            self.add_error("latitud", MENSAJE_UBICACION_HALLAZGO)
        elif not sin_punto and not geo.en_zona(datos["longitud"], datos["latitud"]):
            self.add_error("latitud", geo.MENSAJE_FUERA_DE_ZONA)
        return datos

    def datos_animal(self):
        return {campo: self.cleaned_data[campo] for campo in ("especie", "tamano", "raza", "color")}

    def paso_con_error(self):
        """El paso del asistente donde hay que volver para corregir; el último si no hay error."""
        pasos = [_PASO_HALLAZGO.get(campo, 4) for campo in self.errors]
        return min(pasos, default=4)


MENSAJE_FOTOS = "Subí al menos una foto de la mascota"
MENSAJE_MUCHAS_FOTOS = f"Podés subir hasta {MAX_FOTOS} fotos"
MENSAJE_TELEFONO = "Ingresá un teléfono válido"
VALIDAR_TELEFONO = RegexValidator(r"^[0-9+\-() ]{6,30}$", MENSAJE_TELEFONO)
# Una edad entera de 0 a 30, como pide FichaForm (para revisar el paso en el navegador).
PATRON_EDAD = r"^([0-9]|[12][0-9]|30)$"


_EXTRAS_ADOPCION = ("fotos", "recortes", "latitud", "longitud", "descripcion", "telefono_visible")
_PASO_ADOPCION = {
    "fotos": 2,
    "latitud": 3,
    "longitud": 3,
    "descripcion": 4,
    "telefono_visible": 4,
}


class AltaAdopcionForm(FichaForm):
    """Alta directa en adopción: los datos de la ficha más fotos, ubicación y publicación."""

    fotos = CampoVariosArchivos(label="Fotos", required=False)
    recortes = CampoRecortes()
    latitud = forms.FloatField(required=False, min_value=-90, max_value=90)
    longitud = forms.FloatField(required=False, min_value=-180, max_value=180)
    descripcion = forms.CharField(
        label="Descripción",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    telefono_visible = forms.CharField(
        label="Teléfono visible (opcional)",
        max_length=30,
        required=False,
        validators=[VALIDAR_TELEFONO],
    )

    # Lo que revisa el navegador antes de pasar de paso (static/js/pasos.js). El servidor lo
    # vuelve a revisar al publicar (clean).
    MENSAJES_DE_PASO = {
        "fotos": MENSAJE_FOTOS,
        "muchas_fotos": MENSAJE_MUCHAS_FOTOS,
        "ubicacion": MENSAJE_UBICACION,
    }
    MAXIMO_DE_FOTOS = MAX_FOTOS

    def __init__(self, *args, tiene_domicilio, **kwargs):
        super().__init__(*args, **kwargs)
        self.tiene_domicilio = tiene_domicilio
        self.fields["descripcion"].validators.append(NoOfensivo(MENSAJE_TEXTO_OFENSIVO))
        self.fields["fotos"].widget.attrs["accept"] = "image/jpeg,image/png,image/webp"
        especie = self.fields["especie"]
        especie.widget.attrs["data-requerido"] = especie.error_messages["required"]
        self.fields["edad_estimada"].widget.attrs.update(
            {"data-patron": PATRON_EDAD, "data-mensaje-patron": MENSAJE_EDAD}
        )
        self.fields["telefono_visible"].widget.attrs.update(
            {
                "data-patron": VALIDAR_TELEFONO.regex.pattern,
                "data-mensaje-patron": MENSAJE_TELEFONO,
            }
        )

    def clean(self):
        datos = super().clean()
        fotos = datos.get("fotos") or []
        if not fotos and "fotos" not in self.errors:
            self.add_error("fotos", MENSAJE_FOTOS)
        if len(fotos) > MAX_FOTOS:
            self.add_error("fotos", MENSAJE_MUCHAS_FOTOS)
        sin_punto = datos.get("latitud") is None or datos.get("longitud") is None
        if not self.tiene_domicilio and sin_punto and "latitud" not in self.errors:
            self.add_error("latitud", MENSAJE_UBICACION)
        return datos

    def datos_ficha(self):
        return {campo: self.cleaned_data[campo] for campo in CAMPOS_EDITABLES}

    def campos_datos(self):
        return [campo for campo in super().campos_datos() if campo.name not in _EXTRAS_ADOPCION]

    def paso_con_error(self):
        """El paso del asistente donde hay que volver para corregir; el último si no hay error."""
        pasos = [_PASO_ADOPCION.get(campo, 1) for campo in self.errors]
        return min(pasos, default=4)


class OfrecerAdopcionForm(forms.Form):
    """Ofrecer en adopción una ficha que ya existe: ubicación (si falta) y publicación."""

    latitud = forms.FloatField(required=False, min_value=-90, max_value=90)
    longitud = forms.FloatField(required=False, min_value=-180, max_value=180)
    descripcion = forms.CharField(
        label="Descripción",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    telefono_visible = forms.CharField(
        label="Teléfono visible (opcional)",
        max_length=30,
        required=False,
        validators=[VALIDAR_TELEFONO],
    )

    def __init__(self, *args, tiene_domicilio, **kwargs):
        super().__init__(*args, **kwargs)
        self.tiene_domicilio = tiene_domicilio
        self.fields["descripcion"].validators.append(NoOfensivo(MENSAJE_TEXTO_OFENSIVO))
        for campo in ("descripcion", "telefono_visible"):
            self.fields[campo].widget.attrs.setdefault("class", CLASE_CAMPO)

    def clean(self):
        datos = super().clean()
        sin_punto = datos.get("latitud") is None or datos.get("longitud") is None
        if not self.tiene_domicilio and sin_punto and "latitud" not in self.errors:
            self.add_error("latitud", MENSAJE_UBICACION)
        return datos


class EditarPublicacionForm(forms.ModelForm):
    """Lo que se puede cambiar de una publicación propia: la descripción y, si es de
    adopción o tránsito, el teléfono visible."""

    descripcion = forms.CharField(
        label="Descripción",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
        validators=[NoOfensivo(MENSAJE_TEXTO_OFENSIVO)],
    )
    telefono_visible = forms.CharField(
        label="Teléfono visible (opcional)",
        max_length=30,
        required=False,
        validators=[VALIDAR_TELEFONO],
    )

    class Meta:
        model = Publicacion
        fields = ("descripcion", "telefono_visible")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.tipo not in (Publicacion.Tipo.ADOPCION, Publicacion.Tipo.TRANSITO):
            del self.fields["telefono_visible"]
        for campo in self.fields.values():
            campo.widget.attrs["class"] = CLASE_CAMPO


MENSAJE_FOTO_ANIMAL = "Subí una foto del animal"
MENSAJE_UBICACION_AVISTAMIENTO = "Indicá dónde lo viste en el mapa o con el GPS"


class PeligrosoForm(forms.Form):
    """Avistamiento de un animal peligroso: foto, ubicación exacta y datos del animal."""

    foto = forms.FileField(label="Foto", required=False)
    recortes = CampoRecortes()
    latitud = forms.FloatField(required=False, min_value=-90, max_value=90)
    longitud = forms.FloatField(required=False, min_value=-180, max_value=180)
    cantidad_estimada = forms.IntegerField(
        label="Cantidad estimada de animales", min_value=1, max_value=999, initial=1
    )
    especie = forms.ChoiceField(
        label="Especie (si la conocés)",
        choices=[("", "No sé"), *FichaAnimal.Especie.choices],
        required=False,
    )
    estado_aparente = forms.CharField(
        label="Situación (estado aparente)", max_length=100, required=False
    )
    descripcion = forms.CharField(
        label="Descripción",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre in ("estado_aparente", "descripcion"):
            self.fields[nombre].validators.append(NoOfensivo(MENSAJE_TEXTO_OFENSIVO))
        for campo in self.fields.values():
            campo.widget.attrs["class"] = CLASE_CAMPO

    def clean(self):
        datos = super().clean()
        if not datos.get("foto"):
            self.add_error("foto", MENSAJE_FOTO_ANIMAL)
        sin_punto = datos.get("latitud") is None or datos.get("longitud") is None
        if sin_punto and "latitud" not in self.errors:
            self.add_error("latitud", MENSAJE_UBICACION_AVISTAMIENTO)
        elif not sin_punto and not geo.en_zona(datos["longitud"], datos["latitud"]):
            self.add_error("latitud", geo.MENSAJE_FUERA_DE_ZONA)
        return datos


class SilvestreForm(PeligrosoForm):
    """Avistamiento de fauna silvestre: como el peligroso, pero sin elegir especie."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        del self.fields["especie"]  # no es perro ni gato: lo cuenta en la descripción
        del self.fields["recortes"]  # no va al mapa: su foto no necesita miniatura elegida
        self.fields["descripcion"].label = "Descripción (qué animal creés que es)"


class FiltroPublicacionesForm(forms.Form):
    """Filtros del listado de publicaciones del panel. Todos son opcionales."""

    q = forms.CharField(label="Descripción, mascota o autor", required=False, max_length=150)
    tipo = forms.ChoiceField(
        label="Tipo", required=False, choices=[("", "Todos los tipos"), *Publicacion.Tipo.choices]
    )
    estado = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todos los estados"), *Publicacion.Estado.choices],
    )
