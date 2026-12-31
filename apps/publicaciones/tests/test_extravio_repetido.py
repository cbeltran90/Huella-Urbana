import pytest
from django.urls import reverse
from model_bakery import baker

from apps.fichas import oferta
from apps.fichas.models import FichaAnimal
from apps.publicaciones import servicios
from apps.publicaciones.forms import ExtravioForm
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

Tipo, Estado = Publicacion.Tipo, Publicacion.Estado

pytestmark = pytest.mark.django_db


@pytest.fixture
def ficha(ana):
    return baker.make(FichaAnimal, especie="perro", responsable=ana)


def test_no_se_repite_un_extravio_abierto(ana, ficha, con_domicilio):
    servicios.publicar_extravio(ana, ficha=ficha)

    with pytest.raises(ValueError, match="ya tiene un extravío publicado"):
        servicios.publicar_extravio(ana, ficha=ficha)

    assert ficha.publicaciones.filter(tipo=Tipo.EXTRAVIO).count() == 1


def test_con_el_extravio_resuelto_se_puede_publicar_otro(ana, ficha, con_domicilio):
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha, estado=Estado.RESUELTA)

    servicios.publicar_extravio(ana, ficha=ficha)

    assert ficha.publicaciones.filter(tipo=Tipo.EXTRAVIO, estado=Estado.VIGENTE).count() == 1


def test_el_extravio_de_otra_mascota_no_impide_publicar(ana, ficha, con_domicilio):
    otra = baker.make(FichaAnimal, especie="gato", responsable=ana)
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=otra)

    publicacion = servicios.publicar_extravio(ana, ficha=ficha)

    assert publicacion.ficha == ficha


def test_el_formulario_avisa_que_ya_tiene_un_extravio(ana, ficha):
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)
    form = ExtravioForm({"ficha": ficha.pk}, usuario=ana, tiene_domicilio=True)

    assert not form.is_valid()
    assert form.errors["ficha"] == [oferta.MENSAJE_YA_TIENE_EXTRAVIO]


def test_el_mensaje_habla_de_mascota():
    assert oferta.MENSAJE_YA_TIENE_EXTRAVIO == "Esta mascota ya tiene un extravío publicado."


def test_al_pedirlo_por_la_pantalla_se_muestra_el_motivo(entrar, ana, ficha, con_domicilio):
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)

    respuesta = entrar(ana).post(reverse("publicaciones:publicar_extravio"), {"ficha": ficha.pk})

    assert respuesta.status_code == 200
    assert oferta.MENSAJE_YA_TIENE_EXTRAVIO in respuesta.content.decode()
    assert ficha.publicaciones.filter(tipo=Tipo.EXTRAVIO).count() == 1
