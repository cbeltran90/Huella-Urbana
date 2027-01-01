import pytest
from django.urls import reverse
from model_bakery import baker

from apps.fichas.models import FichaAnimal
from apps.publicaciones import resolucion
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Tipo, Estado, Resultado = Publicacion.Tipo, Publicacion.Estado, Publicacion.Resultado


@pytest.fixture
def caso(ana):
    ficha = baker.make(FichaAnimal, especie="perro", responsable=ana)
    extravio = hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)
    return ficha, extravio


def cerrar(ficha):
    return reverse("publicaciones:resolver_caso", args=[ficha.pk])


def test_sin_elegir_el_resultado_es_resuelto(ana, caso):
    ficha, extravio = caso

    resolucion.resolver_caso(ficha, ana)

    extravio.refresh_from_db()
    assert extravio.estado == Estado.RESUELTA
    assert extravio.resultado == Resultado.RESUELTO


def test_se_puede_cerrar_como_cancelado(ana, caso):
    ficha, extravio = caso
    hallazgo = hacer_publicacion(ana, tipo=Tipo.HALLAZGO, ficha=ficha)

    resolucion.resolver_caso(ficha, ana, Resultado.CANCELADO)

    for publicacion in (extravio, hallazgo):
        publicacion.refresh_from_db()
        assert publicacion.estado == Estado.RESUELTA
        assert publicacion.resultado == Resultado.CANCELADO


def test_un_resultado_que_no_existe_no_cierra_nada(ana, caso):
    ficha, extravio = caso

    with pytest.raises(ValueError):
        resolucion.resolver_caso(ficha, ana, "inventado")

    extravio.refresh_from_db()
    assert extravio.estado == Estado.VIGENTE
    assert extravio.resultado == ""


def test_una_publicacion_vigente_no_tiene_resultado(caso):
    _, extravio = caso

    assert extravio.resultado == ""


def test_la_pantalla_ofrece_los_dos_resultados(entrar, ana, caso):
    ficha, _ = caso

    html = entrar(ana).get(cerrar(ficha)).content.decode()

    assert 'name="resultado"' in html
    assert Resultado.RESUELTO.label in html
    assert Resultado.CANCELADO.label in html


def test_al_confirmar_se_guarda_el_resultado_elegido(entrar, ana, caso):
    ficha, extravio = caso

    entrar(ana).post(cerrar(ficha), {"resultado": Resultado.CANCELADO})

    extravio.refresh_from_db()
    assert extravio.estado == Estado.RESUELTA
    assert extravio.resultado == Resultado.CANCELADO


def test_al_confirmar_sin_elegir_queda_como_resuelto(entrar, ana, caso):
    ficha, extravio = caso

    entrar(ana).post(cerrar(ficha))

    extravio.refresh_from_db()
    assert extravio.resultado == Resultado.RESUELTO


def test_un_resultado_invalido_vuelve_a_pedirlo_sin_cerrar(entrar, ana, caso):
    ficha, extravio = caso

    respuesta = entrar(ana).post(cerrar(ficha), {"resultado": "inventado"})

    assert respuesta.status_code == 200
    assert "Elegí cómo terminó el caso" in respuesta.content.decode()
    extravio.refresh_from_db()
    assert extravio.estado == Estado.VIGENTE


def test_la_publicacion_sin_ficha_tambien_guarda_el_resultado(entrar, ana):
    suelta = hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=None)

    entrar(ana).post(
        reverse("publicaciones:retirar_suelta", args=[suelta.pk]),
        {"resultado": Resultado.CANCELADO},
    )

    suelta.refresh_from_db()
    assert suelta.estado == Estado.RESUELTA
    assert suelta.resultado == Resultado.CANCELADO


def test_el_caso_resuelto_muestra_como_termino(entrar, ana):
    publicacion = hacer_publicacion(
        ana, tipo=Tipo.EXTRAVIO, ficha=None, estado=Estado.RESUELTA, resultado=Resultado.CANCELADO
    )

    html = entrar(ana).get(reverse("publicaciones:detalle", args=[publicacion.pk])).content.decode()

    assert Resultado.CANCELADO.label in html
