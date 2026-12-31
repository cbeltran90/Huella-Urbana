from django import forms
from django.contrib.gis.geos import Point

from apps.fichas.models import FichaAnimal

from . import servicios
from .models import Alojamiento, Postulacion
from .moderacion import ABIERTOS, CERRADOS, CON_ROL, SIN_ROL


class PerfilTransitoForm(forms.Form):
    """Perfil de hogar de tránsito.

    La obligatoriedad y los rangos los decide el servicio, así el aviso lista a la vez todo
    lo que falta.
    """

    especies = forms.MultipleChoiceField(
        label="Especies que acepta",
        required=False,
        choices=FichaAnimal.Especie.choices,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"invalid_choice": servicios.MENSAJE_ESPECIE_INVALIDA},
    )
    tamano_maximo = forms.ChoiceField(
        label="Tamaño máximo",
        required=False,
        choices=[("", "Elegí una opción"), *FichaAnimal.Tamano.choices],
        error_messages={"invalid_choice": servicios.MENSAJE_TAMANO_INVALIDO},
    )
    duracion_maxima_dias = forms.IntegerField(
        label="Duración máxima (días)",
        required=False,
        error_messages={"invalid": "Indicá la cantidad de días con un número"},
    )
    acepta_medicacion = forms.BooleanField(label="Acepto mascotas con medicación", required=False)
    acepta_conducta = forms.BooleanField(
        label="Acepto mascotas con problemas de conducta", required=False
    )
    disponibilidad = forms.TypedChoiceField(
        label="Disponibilidad",
        required=False,
        choices=[("True", "Disponible"), ("False", "En pausa")],
        coerce=lambda valor: valor == "True",
        empty_value=None,
        error_messages={"invalid_choice": "Elegí si estás disponible o en pausa"},
    )
    pausa_hasta = forms.DateField(
        label="Fecha de reanudación",
        required=False,
        error_messages={"invalid": "Indicá una fecha válida"},
    )
    cupo_declarado = forms.IntegerField(
        label="Cupo",
        required=False,
        error_messages={"invalid": "Indicá el cupo con un número"},
    )
    confirmar_exceso = forms.BooleanField(required=False)


class PostulacionForm(forms.Form):
    """Canal de contacto de la postulación; el servicio valida que no esté vacío ni sea largo."""

    contacto = forms.CharField(label="Canal de contacto", required=False)


class SolicitudTransitoForm(forms.Form):
    """Contacto y punto del animal para solicitar tránsito.

    El contacto lo carga solo un moderador. El punto se pide solo si hace falta; el
    servicio valida el largo del contacto y que el punto esté en la zona.
    """

    contacto = forms.CharField(label="Contacto de quien lo tiene", required=False)
    latitud = forms.FloatField(required=False, min_value=-90, max_value=90)
    longitud = forms.FloatField(required=False, min_value=-180, max_value=180)

    def punto(self):
        """El punto marcado en el mapa, o None si no se marcó."""
        latitud = self.cleaned_data.get("latitud")
        longitud = self.cleaned_data.get("longitud")
        if latitud is None or longitud is None:
            return None
        return Point(longitud, latitud, srid=4326)


class FiltroHogaresForm(forms.Form):
    """Filtros del listado de hogares de tránsito del panel. Todos son opcionales."""

    q = forms.CharField(label="Correo o nombre de usuario", required=False, max_length=150)
    estado = forms.ChoiceField(
        label="Rol de hogar",
        required=False,
        choices=[
            ("", "Todos"),
            (CON_ROL, "Con el rol de hogar"),
            (SIN_ROL, "Sin el rol (perfil desactivado)"),
        ],
    )


class FiltroAlojamientosForm(forms.Form):
    """Filtros del listado de alojamientos del panel. Todos son opcionales."""

    q = forms.CharField(label="Mascota u hogar", required=False, max_length=150)
    estado = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todos"), (ABIERTOS, "Abiertos"), (CERRADOS, "Cerrados")],
    )
    motivo = forms.ChoiceField(
        label="Motivo de cierre",
        required=False,
        choices=[("", "Todos los motivos"), *Alojamiento.MotivoFin.choices],
    )


class FiltroPostulacionesForm(forms.Form):
    """Filtros del listado de postulaciones del panel. Todos son opcionales."""

    q = forms.CharField(label="Mascota o postulante", required=False, max_length=150)
    tipo = forms.ChoiceField(
        label="Tipo", required=False, choices=[("", "Todos los tipos"), *Postulacion.Tipo.choices]
    )
    estado = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todos los estados"), *Postulacion.Estado.choices],
    )
