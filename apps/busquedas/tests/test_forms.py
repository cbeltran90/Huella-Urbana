import pytest

from apps.busquedas.forms import MENSAJE_ESPECIE, BusquedaForm
from apps.fichas.forms import MENSAJE_TEXTO_OFENSIVO


def test_alcanza_con_la_especie():
    assert BusquedaForm({"especie": "perro"}).is_valid()


def test_sin_especie_la_pide():
    form = BusquedaForm({"tamano": "mediano", "color": "negro"})

    assert form.errors == {"especie": [MENSAJE_ESPECIE]}


@pytest.mark.parametrize("campo", ["especie", "tamano"])
def test_rechaza_una_opcion_que_no_existe(campo):
    form = BusquedaForm({"especie": "perro", campo: "otra"})

    assert list(form.errors) == [campo]


def test_rechaza_un_color_ofensivo():
    form = BusquedaForm({"especie": "perro", "color": "mierda"})

    assert form.errors == {"color": [MENSAJE_TEXTO_OFENSIVO]}
