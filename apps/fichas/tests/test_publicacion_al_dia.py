import pytest
from model_bakery import baker

from apps.fichas import servicios
from apps.fichas.models import FichaAnimal
from apps.publicaciones.models import Publicacion
from apps.publicaciones.tests.conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Estado = Publicacion.Estado


@pytest.fixture
def ficha(ana):
    datos = {"especie": "perro", "tamano": "mediano", "color": "negro", "raza": "mestizo"}
    return baker.make(FichaAnimal, responsable=ana, **datos)


def publicar(ana, ficha, **campos):
    datos = {"especie": "perro", "tamano": "mediano", "color": "negro", "raza": "mestizo"}
    return hacer_publicacion(ana, ficha=ficha, **{**datos, **campos})


def test_al_editar_la_ficha_se_actualiza_la_publicacion_vigente(ana, ficha):
    publicacion = publicar(ana, ficha, tipo=Publicacion.Tipo.EXTRAVIO)

    servicios.editar_ficha(ficha, {"color": "blanco", "tamano": "grande", "raza": "galgo"})

    publicacion.refresh_from_db()
    assert publicacion.color == "blanco"
    assert publicacion.tamano == "grande"
    assert publicacion.raza == "galgo"
    assert publicacion.especie == "perro"


def test_la_publicacion_resuelta_conserva_lo_que_decia(ana, ficha):
    publicacion = publicar(ana, ficha, tipo=Publicacion.Tipo.EXTRAVIO, estado=Estado.RESUELTA)

    servicios.editar_ficha(ficha, {"color": "blanco"})

    publicacion.refresh_from_db()
    assert publicacion.color == "negro"


def test_la_publicacion_de_otra_ficha_no_cambia(ana, ficha):
    otra = baker.make(FichaAnimal, especie="perro", color="negro", responsable=ana)
    publicacion = publicar(ana, otra, tipo=Publicacion.Tipo.EXTRAVIO)

    servicios.editar_ficha(ficha, {"color": "blanco"})

    publicacion.refresh_from_db()
    assert publicacion.color == "negro"


def test_editar_otros_datos_no_toca_la_publicacion(ana, ficha):
    publicacion = publicar(ana, ficha, tipo=Publicacion.Tipo.ADOPCION, color="gris")

    servicios.editar_ficha(ficha, {"nombre": "Rex"})

    publicacion.refresh_from_db()
    assert publicacion.color == "gris"


def test_cambia_la_especie_de_las_publicaciones_vigentes(ana, ficha):
    publicacion = publicar(ana, ficha, tipo=Publicacion.Tipo.ADOPCION)

    servicios.editar_ficha(ficha, {"especie": "gato"})

    publicacion.refresh_from_db()
    assert publicacion.especie == "gato"
