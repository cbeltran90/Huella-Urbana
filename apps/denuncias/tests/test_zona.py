import pytest

from apps.cuentas import geo
from apps.denuncias.forms import DenunciaForm

pytestmark = pytest.mark.django_db


def formulario(latitud, longitud):
    form = DenunciaForm(
        {"descripcion": "Perro atado sin agua", "latitud": latitud, "longitud": longitud}
    )
    form.is_valid()
    return form


def test_un_punto_fuera_de_la_zona_no_se_acepta():
    form = formulario(-34.6037, -58.3816)  # Buenos Aires

    assert form.errors["latitud"] == [geo.MENSAJE_FUERA_DE_ZONA]


def test_un_punto_en_ushuaia_no_da_error_de_ubicacion():
    form = formulario(-54.8025, -68.3040)

    assert "latitud" not in form.errors


def test_sin_punto_sigue_pidiendo_que_lo_marque():
    form = DenunciaForm({"descripcion": "Perro atado sin agua"})
    form.is_valid()

    assert "latitud" in form.errors
    assert geo.MENSAJE_FUERA_DE_ZONA not in form.errors["latitud"]
