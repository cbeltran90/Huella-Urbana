import pytest
from django.urls import reverse
from model_bakery import baker

from apps.fichas import oferta
from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Tipo = Publicacion.Tipo


@pytest.fixture
def sin_foto(ana):
    return baker.make(FichaAnimal, especie="perro", nombre="Rex", responsable=ana)


def test_sin_fotos_no_se_ofrece_en_adopcion(ana, sin_foto, con_domicilio):
    with pytest.raises(oferta.OfertaNoPermitida) as error:
        oferta.ofrecer_en_adopcion(sin_foto, ana)

    assert str(error.value) == oferta.MENSAJE_SIN_FOTO
    sin_foto.refresh_from_db()
    assert sin_foto.estado == FichaAnimal.Estado.REGISTRADO
    assert not sin_foto.publicaciones.filter(tipo=Tipo.ADOPCION).exists()


def test_con_una_foto_se_ofrece_en_adopcion(ana, sin_foto, con_domicilio):
    baker.make(Fotografia, ficha=sin_foto, archivo="fichas/rex.jpg")

    oferta.ofrecer_en_adopcion(sin_foto, ana)

    sin_foto.refresh_from_db()
    assert sin_foto.estado == FichaAnimal.Estado.EN_ADOPCION


def test_la_ficha_sin_fotos_explica_que_hay_que_subir_una(entrar, ana, sin_foto):
    contenido = entrar(ana).get(reverse("fichas:detalle", args=[sin_foto.pk])).content.decode()

    assert reverse("fichas:ofrecer", args=[sin_foto.pk]) not in contenido
    assert "subí al menos una foto" in contenido


def test_la_ficha_con_foto_ofrece_la_adopcion(entrar, ana, sin_foto):
    baker.make(Fotografia, ficha=sin_foto, archivo="fichas/rex.jpg")

    contenido = entrar(ana).get(reverse("fichas:detalle", args=[sin_foto.pk])).content.decode()

    assert reverse("fichas:ofrecer", args=[sin_foto.pk]) in contenido
    assert "subí al menos una foto" not in contenido


def test_con_extravio_y_sin_fotos_se_explica_primero_el_extravio(entrar, ana, sin_foto):
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=sin_foto)

    contenido = entrar(ana).get(reverse("fichas:detalle", args=[sin_foto.pk])).content.decode()

    assert "cerrá primero el extravío" in contenido
    assert "subí al menos una foto" not in contenido


def test_al_pedirlo_igual_por_la_pantalla_se_muestra_el_motivo(
    entrar, ana, sin_foto, con_domicilio
):
    respuesta = entrar(ana).post(reverse("fichas:ofrecer", args=[sin_foto.pk]), {})

    assert respuesta.status_code == 200
    assert oferta.MENSAJE_SIN_FOTO in respuesta.content.decode()
