import pytest

from apps.fichas.models import FichaAnimal
from apps.publicaciones.forms import ExtravioForm, HallazgoForm

pytestmark = pytest.mark.django_db

FORMULARIOS = [ExtravioForm, HallazgoForm]
LARGO_RAZA = FichaAnimal._meta.get_field("raza").max_length
LARGO_COLOR = FichaAnimal._meta.get_field("color").max_length


def armar(formulario, datos, usuario):
    if formulario is ExtravioForm:
        return ExtravioForm(datos, usuario=usuario, tiene_domicilio=True)
    return formulario(datos)


@pytest.mark.parametrize("formulario", FORMULARIOS)
@pytest.mark.parametrize(
    ("campo", "largo"), [("raza", LARGO_RAZA), ("color", LARGO_COLOR)], ids=["raza", "color"]
)
def test_un_texto_mas_largo_que_el_de_la_ficha_se_rechaza(formulario, campo, largo, ana):
    form = armar(formulario, {"especie": "perro", campo: "a" * (largo + 1)}, ana)

    form.is_valid()

    assert campo in form.errors


@pytest.mark.parametrize("formulario", FORMULARIOS)
@pytest.mark.parametrize(
    ("campo", "largo"), [("raza", LARGO_RAZA), ("color", LARGO_COLOR)], ids=["raza", "color"]
)
def test_un_texto_del_largo_justo_de_la_ficha_se_acepta(formulario, campo, largo, ana):
    form = armar(formulario, {"especie": "perro", campo: "a" * largo}, ana)

    form.is_valid()

    assert campo not in form.errors


@pytest.mark.parametrize("formulario", FORMULARIOS)
def test_el_navegador_limita_el_largo_igual_que_la_ficha(formulario, ana):
    form = armar(formulario, None, ana)

    assert form.fields["raza"].max_length == LARGO_RAZA
    assert form.fields["color"].max_length == LARGO_COLOR
