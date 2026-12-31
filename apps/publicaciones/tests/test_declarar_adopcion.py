import pytest
from django.urls import reverse
from model_bakery import baker

from apps.adopcion.models import Adopcion
from apps.fichas import declaracion
from apps.fichas.models import FichaAnimal
from apps.fichas.permisos import tiene_adopcion_registrada
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Estado = FichaAnimal.Estado


@pytest.fixture
def hallada(ana):
    """Un animal hallado por ana, que lo tiene consigo, con su hallazgo vigente."""
    return baker.make(
        FichaAnimal, especie="perro", estado=Estado.SIN_RESPONSABLE, cuidador=ana, es_privada=False
    )


@pytest.fixture
def hallazgo(ana, hallada):
    return hacer_publicacion(ana, tipo=Publicacion.Tipo.HALLAZGO, ficha=hallada)


def test_puede_quien_lo_tiene_a_cargo(hallada, ana):
    assert declaracion.puede_declarar_adopcion(ana, hallada)


def test_puede_quien_publico_el_hallazgo_aunque_no_lo_tenga(hallada, hallazgo, ana):
    hallada.cuidador = None
    hallada.save(update_fields=["cuidador"])

    assert declaracion.puede_declarar_adopcion(ana, hallada)


def test_no_puede_otra_persona(hallada, hallazgo, beto):
    assert not declaracion.puede_declarar_adopcion(beto, hallada)


def test_no_puede_si_la_ficha_no_esta_sin_responsable(hallada, ana):
    hallada.estado = Estado.EN_ADOPCION
    hallada.save(update_fields=["estado"])

    assert not declaracion.puede_declarar_adopcion(ana, hallada)


def test_declarar_registra_la_adopcion_y_cierra_el_hallazgo(hallada, hallazgo, ana):
    adopcion = declaracion.declarar_adopcion_por_hallazgo(hallada, ana)

    hallada.refresh_from_db()
    hallazgo.refresh_from_db()
    assert hallada.estado == Estado.REGISTRADO
    assert hallada.responsable == ana
    assert hallada.cuidador is None
    assert hallada.sin_responsable_desde is None
    assert adopcion.adoptante == ana
    assert adopcion.entregado_por is None
    assert tiene_adopcion_registrada(hallada)
    assert hallazgo.estado == Publicacion.Estado.RESUELTA
    assert hallazgo.ficha == hallada


def test_no_declara_quien_no_corresponde(hallada, hallazgo, beto):
    with pytest.raises(declaracion.DeclaracionNoPermitida) as error:
        declaracion.declarar_adopcion_por_hallazgo(hallada, beto)

    assert str(error.value) == (
        "Solo quien encontró a la mascota o la tiene a su cargo puede declarar "
        "que se queda con ella."
    )

    hallada.refresh_from_db()
    assert hallada.estado == Estado.SIN_RESPONSABLE
    assert not Adopcion.objects.exists()


def test_la_vista_pide_confirmacion_y_no_cambia_nada(entrar, hallada, ana):
    url = reverse("fichas:quedarme", args=[hallada.pk])

    respuesta = entrar(ana).get(url)
    assert respuesta.status_code == 200
    assert "Sí, me quedo con la mascota" in respuesta.content.decode()

    hallada.refresh_from_db()
    assert hallada.estado == Estado.SIN_RESPONSABLE


def test_la_vista_confirma(entrar, hallada, hallazgo, ana):
    url = reverse("fichas:quedarme", args=[hallada.pk])

    respuesta = entrar(ana).post(url)

    assert respuesta.status_code == 302
    hallada.refresh_from_db()
    assert hallada.estado == Estado.REGISTRADO
    assert hallada.responsable == ana


def test_la_vista_rechaza_a_otra_persona(entrar, hallada, beto):
    url = reverse("fichas:quedarme", args=[hallada.pk])

    assert entrar(beto).post(url).status_code == 403
    hallada.refresh_from_db()
    assert hallada.estado == Estado.SIN_RESPONSABLE


def test_la_ficha_ofrece_el_boton_solo_a_quien_corresponde(entrar, hallada, ana, beto):
    url = reverse("fichas:detalle", args=[hallada.pk])

    contenido = entrar(ana).get(url).content.decode()
    assert "Me quedo con la mascota" in contenido
    assert "Compatible con otras mascotas" in contenido
    assert "Me quedo con la mascota" not in entrar(beto).get(url).content.decode()
