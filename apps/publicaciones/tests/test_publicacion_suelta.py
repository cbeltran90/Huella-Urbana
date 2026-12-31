import pytest
from django.urls import reverse

from apps.fichas.models import FichaAnimal
from apps.publicaciones import resolucion
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Tipo, Estado = Publicacion.Tipo, Publicacion.Estado


@pytest.fixture
def suelta(ana):
    return hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=None, descripcion="Se perdió Toby")


@pytest.mark.parametrize("tipo", [Tipo.EXTRAVIO, Tipo.HALLAZGO])
def test_su_autor_la_retira_sin_ficha(ana, tipo):
    publicacion = hacer_publicacion(ana, tipo=tipo, ficha=None)

    assert resolucion.como_se_retira(publicacion, ana) == "suelta"


def test_otra_persona_no_ve_como_retirarla(suelta, beto):
    assert resolucion.como_se_retira(suelta, beto) is None


def test_retirarla_la_resuelve(suelta, ana):
    resolucion.retirar_suelta(suelta, ana)

    suelta.refresh_from_db()
    assert suelta.estado == Estado.RESUELTA


def test_otra_persona_no_puede_retirarla(suelta, beto):
    with pytest.raises(PermissionError):
        resolucion.retirar_suelta(suelta, beto)

    suelta.refresh_from_db()
    assert suelta.estado == Estado.VIGENTE


def test_una_publicacion_con_ficha_no_es_suelta(ana):
    ficha = FichaAnimal.objects.create(especie="perro", responsable=ana)
    publicacion = hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)

    assert not resolucion.puede_retirar_suelta(publicacion, ana)


def test_una_ya_resuelta_no_se_retira_de_nuevo(suelta, ana):
    resolucion.retirar_suelta(suelta, ana)

    assert not resolucion.puede_retirar_suelta(suelta, ana)


def test_la_pantalla_pide_confirmar_y_no_cambia_nada(entrar, suelta, ana):
    respuesta = entrar(ana).get(reverse("publicaciones:retirar_suelta", args=[suelta.pk]))

    assert respuesta.status_code == 200
    suelta.refresh_from_db()
    assert suelta.estado == Estado.VIGENTE


def test_al_confirmar_se_retira_y_vuelve_a_mis_publicaciones(entrar, suelta, ana):
    respuesta = entrar(ana).post(reverse("publicaciones:retirar_suelta", args=[suelta.pk]))

    assert respuesta.status_code == 302
    assert respuesta.url == reverse("publicaciones:mis_publicaciones")
    suelta.refresh_from_db()
    assert suelta.estado == Estado.RESUELTA


def test_otra_persona_recibe_403(entrar, suelta, beto):
    respuesta = entrar(beto).post(reverse("publicaciones:retirar_suelta", args=[suelta.pk]))

    assert respuesta.status_code == 403
    suelta.refresh_from_db()
    assert suelta.estado == Estado.VIGENTE


def test_mis_publicaciones_ofrece_retirarla(entrar, suelta, ana):
    contenido = entrar(ana).get(reverse("publicaciones:mis_publicaciones")).content.decode()

    assert reverse("publicaciones:retirar_suelta", args=[suelta.pk]) in contenido


def test_el_detalle_explica_que_se_retira_desde_ahi(entrar, suelta, ana):
    url = reverse("publicaciones:detalle", args=[suelta.pk])
    contenido = entrar(ana).get(url).content.decode()

    assert reverse("publicaciones:retirar_suelta", args=[suelta.pk]) in contenido
    assert "se retira desde acá" in contenido


def test_el_detalle_no_la_ofrece_a_otra_persona(entrar, suelta, beto):
    url = reverse("publicaciones:detalle", args=[suelta.pk])
    contenido = entrar(beto).get(url).content.decode()

    assert reverse("publicaciones:retirar_suelta", args=[suelta.pk]) not in contenido
