import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.cuentas import geo
from apps.publicaciones.forms import HallazgoForm, PeligrosoForm, SilvestreForm

USHUAIA = {"latitud": "-54.8", "longitud": "-68.3"}
BUENOS_AIRES = {"latitud": "-34.6", "longitud": "-58.4"}
FORMULARIOS = [HallazgoForm, PeligrosoForm, SilvestreForm]


@pytest.mark.parametrize("formulario", FORMULARIOS)
def test_un_punto_fuera_de_ushuaia_se_rechaza(formulario):
    form = formulario(BUENOS_AIRES)

    assert not form.is_valid()
    assert form.errors["latitud"] == [geo.MENSAJE_FUERA_DE_ZONA]


@pytest.mark.parametrize("formulario", FORMULARIOS)
def test_un_punto_en_ushuaia_no_da_error_de_ubicacion(formulario):
    form = formulario(USHUAIA)

    form.is_valid()

    assert "latitud" not in form.errors


@pytest.mark.parametrize("formulario", FORMULARIOS)
def test_sin_punto_sigue_pidiendo_la_ubicacion(formulario):
    form = formulario({})

    form.is_valid()

    assert form.errors["latitud"] != [geo.MENSAJE_FUERA_DE_ZONA]
    assert len(form.errors["latitud"]) == 1


def test_el_hallazgo_vuelve_al_paso_de_la_ubicacion():
    foto = SimpleUploadedFile("foto.jpg", b"x", content_type="image/jpeg")
    form = HallazgoForm({**BUENOS_AIRES, "especie": "perro"}, {"foto": foto})

    assert not form.is_valid()
    assert list(form.errors) == ["latitud"]
    assert form.paso_con_error() == 2
