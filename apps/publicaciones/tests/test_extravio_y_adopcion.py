import pytest
from django.urls import reverse
from model_bakery import baker

from apps.fichas import oferta
from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.publicaciones import servicios
from apps.publicaciones.forms import ExtravioForm
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

Tipo, Estado = Publicacion.Tipo, Publicacion.Estado

pytestmark = pytest.mark.django_db


@pytest.fixture
def ficha(ana):
    ficha = baker.make(FichaAnimal, especie="perro", responsable=ana)
    baker.make(Fotografia, ficha=ficha, archivo="fichas/ficha.jpg")
    return ficha


def test_con_un_extravio_abierto_no_se_ofrece_en_adopcion(ana, ficha, con_domicilio):
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)

    with pytest.raises(oferta.OfertaNoPermitida) as error:
        oferta.ofrecer_en_adopcion(ficha, ana)

    assert str(error.value) == oferta.MENSAJE_CON_EXTRAVIO
    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.REGISTRADO
    assert not ficha.publicaciones.filter(tipo=Tipo.ADOPCION).exists()


def test_con_el_extravio_resuelto_se_ofrece_en_adopcion(ana, ficha, con_domicilio):
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha, estado=Estado.RESUELTA)

    oferta.ofrecer_en_adopcion(ficha, ana)

    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_ADOPCION


def test_el_extravio_de_otra_ficha_no_impide_ofrecer(ana, ficha, con_domicilio):
    otra = baker.make(FichaAnimal, especie="gato", responsable=ana)
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=otra)

    oferta.ofrecer_en_adopcion(ficha, ana)

    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_ADOPCION


def test_la_ficha_explica_que_hay_que_cerrar_el_extravio(entrar, ana, ficha):
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)

    contenido = entrar(ana).get(reverse("fichas:detalle", args=[ficha.pk])).content.decode()

    assert reverse("fichas:ofrecer", args=[ficha.pk]) not in contenido
    assert "cerrá primero el extravío" in contenido


def test_sin_extravio_la_ficha_ofrece_la_adopcion(entrar, ana, ficha):
    contenido = entrar(ana).get(reverse("fichas:detalle", args=[ficha.pk])).content.decode()

    assert reverse("fichas:ofrecer", args=[ficha.pk]) in contenido
    assert "cerrá primero el extravío" not in contenido


def test_al_pedirlo_igual_por_la_pantalla_se_muestra_el_motivo(entrar, ana, ficha, con_domicilio):
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)

    respuesta = entrar(ana).post(reverse("fichas:ofrecer", args=[ficha.pk]), {})

    assert respuesta.status_code == 200
    assert oferta.MENSAJE_CON_EXTRAVIO in respuesta.content.decode()
    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.REGISTRADO


@pytest.mark.parametrize("estado", [FichaAnimal.Estado.EN_ADOPCION, FichaAnimal.Estado.EN_TRANSITO])
def test_no_se_publica_el_extravio_de_una_ficha_en_adopcion(ana, estado):
    ficha = baker.make(FichaAnimal, especie="perro", responsable=ana, estado=estado)
    form = ExtravioForm({"ficha": ficha.pk}, usuario=ana, tiene_domicilio=True)

    assert not form.is_valid()
    assert form.errors["ficha"] == [oferta.MENSAJE_EXTRAVIO_EN_ADOPCION]


def test_el_extravio_de_una_ficha_registrada_se_publica(ana, ficha):
    form = ExtravioForm({"ficha": ficha.pk}, usuario=ana, tiene_domicilio=True)

    form.is_valid()

    assert "ficha" not in form.errors


def test_el_servicio_tampoco_publica_el_extravio_de_una_ficha_en_adopcion(ana, con_domicilio):
    ficha = baker.make(
        FichaAnimal, especie="perro", responsable=ana, estado=FichaAnimal.Estado.EN_ADOPCION
    )

    with pytest.raises(ValueError, match="está en adopción"):
        servicios.publicar_extravio(ana, ficha=ficha)

    assert not Publicacion.objects.filter(tipo=Tipo.EXTRAVIO).exists()


def test_al_pedirlo_por_la_pantalla_se_muestra_el_motivo(entrar, ana, con_domicilio):
    ficha = baker.make(
        FichaAnimal, especie="perro", responsable=ana, estado=FichaAnimal.Estado.EN_ADOPCION
    )

    respuesta = entrar(ana).post(reverse("publicaciones:publicar_extravio"), {"ficha": ficha.pk})

    assert respuesta.status_code == 200
    assert oferta.MENSAJE_EXTRAVIO_EN_ADOPCION in respuesta.content.decode()
    assert not Publicacion.objects.filter(tipo=Tipo.EXTRAVIO).exists()
