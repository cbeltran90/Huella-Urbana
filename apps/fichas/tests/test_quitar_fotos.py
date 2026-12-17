import pytest
from django.urls import reverse
from model_bakery import baker

from apps.fichas import servicios
from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.publicaciones.models import Publicacion
from apps.publicaciones.tests.conftest import hacer_publicacion

pytestmark = pytest.mark.django_db


@pytest.fixture
def ficha(ana):
    return baker.make(FichaAnimal, especie="perro", responsable=ana)


def foto(ficha, nombre="a.jpg"):
    return baker.make(Fotografia, ficha=ficha, archivo=nombre)


def test_se_quita_una_foto(ficha):
    una, otra = foto(ficha, "a.jpg"), foto(ficha, "b.jpg")

    assert servicios.quitar_fotografias(ficha, [una.pk]) == 1

    assert list(ficha.fotografias.all()) == [otra]


def test_las_fotos_de_otra_ficha_se_ignoran(ficha, ana):
    ajena = foto(baker.make(FichaAnimal, especie="gato", responsable=ana))

    assert servicios.quitar_fotografias(ficha, [ajena.pk]) == 0

    assert Fotografia.objects.filter(pk=ajena.pk).exists()


def test_se_puede_quitar_la_ultima_si_nadie_la_necesita(ficha):
    unica = foto(ficha)

    servicios.quitar_fotografias(ficha, [unica.pk])

    assert not ficha.fotografias.exists()


def test_no_se_quita_la_ultima_si_hay_un_hallazgo_vigente(ficha, beto):
    unica = foto(ficha)
    hacer_publicacion(beto, tipo=Publicacion.Tipo.HALLAZGO, ficha=ficha)

    with pytest.raises(servicios.FotoNecesaria):
        servicios.quitar_fotografias(ficha, [unica.pk])

    assert ficha.fotografias.count() == 1


def test_con_otra_foto_si_se_puede_quitar_aunque_haya_adopcion(ficha, beto):
    una, otra = foto(ficha, "a.jpg"), foto(ficha, "b.jpg")
    hacer_publicacion(beto, tipo=Publicacion.Tipo.ADOPCION, ficha=ficha)

    servicios.quitar_fotografias(ficha, [una.pk])

    assert list(ficha.fotografias.all()) == [otra]


def test_la_vista_quita_la_foto_marcada(entrar, ana, ficha):
    una, otra = foto(ficha, "a.jpg"), foto(ficha, "b.jpg")
    url = reverse("fichas:editar", args=[ficha.pk])

    respuesta = entrar(ana).post(url, {"especie": "perro", "quitar_fotos": [una.pk]})

    assert respuesta.status_code == 302
    assert list(ficha.fotografias.all()) == [otra]


def test_la_vista_avisa_si_la_foto_hace_falta(entrar, ana, beto, ficha):
    unica = foto(ficha)
    hacer_publicacion(beto, tipo=Publicacion.Tipo.HALLAZGO, ficha=ficha)
    url = reverse("fichas:editar", args=[ficha.pk])

    respuesta = entrar(ana).post(url, {"especie": "perro", "quitar_fotos": [unica.pk]})

    assert respuesta.status_code == 200
    assert "necesita al menos una" in respuesta.content.decode()
    assert ficha.fotografias.count() == 1


def test_la_pantalla_de_edicion_lista_las_fotos(entrar, ana, ficha):
    foto(ficha)

    respuesta = entrar(ana).get(reverse("fichas:editar", args=[ficha.pk]))

    assert 'name="quitar_fotos"' in respuesta.content.decode()
