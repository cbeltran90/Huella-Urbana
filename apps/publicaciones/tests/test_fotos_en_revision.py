import pytest
from django.urls import reverse
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Rol
from apps.fichas.models import Coincidencia, FichaAnimal
from apps.imagenes.models import Fotografia
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

VISIBLE = "fotos/2026/12/visible.jpg"
MARCADA = "fotos/2026/12/marcada.jpg"


@pytest.fixture
def moderadora(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com",
        "Moderadora",
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=Rol.MODERADOR,
    )


def con_fotos(ficha):
    """Primero la marcada: la primera foto es la que mostraban las pantallas."""
    motivo = Fotografia.MotivoRevision.DUPLICADA
    baker.make(Fotografia, ficha=ficha, archivo=MARCADA, motivo_revision=motivo)
    baker.make(Fotografia, ficha=ficha, archivo=VISIBLE, motivo_revision="")
    return ficha


@pytest.fixture
def ficha(ana):
    return con_fotos(baker.make(FichaAnimal, responsable=ana))


@pytest.fixture
def publicacion(ana, ficha):
    return hacer_publicacion(ana, ficha=ficha)


def detalle(cliente, publicacion):
    return cliente.get(reverse("publicaciones:detalle", args=[publicacion.pk])).content.decode()


def test_la_ficha_ofrece_solo_las_fotos_que_no_esperan_revision(ficha):
    assert [foto.archivo for foto in ficha.fotos_visibles] == [VISIBLE]


def test_el_detalle_no_muestra_la_foto_marcada_a_un_visitante(client, publicacion):
    contenido = detalle(client, publicacion)

    assert VISIBLE in contenido
    assert MARCADA not in contenido


def test_el_detalle_no_muestra_la_foto_marcada_a_otra_persona(entrar, beto, publicacion):
    contenido = detalle(entrar(beto), publicacion)

    assert VISIBLE in contenido
    assert MARCADA not in contenido


def test_el_responsable_ve_todas_las_fotos_de_su_ficha(entrar, ana, publicacion):
    contenido = detalle(entrar(ana), publicacion)

    assert VISIBLE in contenido
    assert MARCADA in contenido


def test_un_moderador_ve_todas_las_fotos(entrar, moderadora, publicacion):
    contenido = detalle(entrar(moderadora), publicacion)

    assert VISIBLE in contenido
    assert MARCADA in contenido


def test_un_avistamiento_sin_ficha_muestra_la_foto_marcada_solo_a_su_autor(
    client, entrar, ana, beto
):
    peligroso = hacer_publicacion(ana, tipo=Publicacion.Tipo.PELIGROSO, ficha=None)
    baker.make(
        Fotografia,
        publicacion=peligroso,
        archivo=MARCADA,
        motivo_revision=Fotografia.MotivoRevision.SIN_ANIMAL,
    )

    assert MARCADA not in detalle(client, peligroso)
    assert MARCADA not in detalle(entrar(beto), peligroso)
    assert MARCADA in detalle(entrar(ana), peligroso)


def test_las_candidatas_no_muestran_la_foto_marcada(entrar, ana, beto, ficha):
    hallazgo = hacer_publicacion(beto, tipo=Publicacion.Tipo.HALLAZGO, ficha=None)
    baker.make(Coincidencia, publicacion=hallazgo, ficha=ficha)

    respuesta = entrar(beto).get(reverse("publicaciones:candidatas", args=[hallazgo.pk]))

    contenido = respuesta.content.decode()
    assert VISIBLE in contenido
    assert MARCADA not in contenido


def test_las_coincidencias_no_muestran_la_foto_marcada_de_la_publicacion(entrar, ana, beto, ficha):
    ficha_del_hallazgo = con_fotos(baker.make(FichaAnimal, responsable=beto))
    hallazgo = hacer_publicacion(beto, tipo=Publicacion.Tipo.HALLAZGO, ficha=ficha_del_hallazgo)
    baker.make(Coincidencia, publicacion=hallazgo, ficha=ficha, elegida_por_autor=True)

    respuesta = entrar(ana).get(reverse("publicaciones:coincidencias"))

    contenido = respuesta.content.decode()
    assert VISIBLE in contenido
    assert MARCADA not in contenido
