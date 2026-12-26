import pytest
from django.urls import reverse

from apps.favoritos import servicios
from apps.favoritos.models import Favorito
from apps.fichas.models import FichaAnimal

from .conftest import hacer_ficha

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
LISTA = "favoritos:mis_favoritas"

pytestmark = pytest.mark.django_db


def url(accion, ficha):
    return reverse(f"favoritos:{accion}", args=[ficha.pk])


def detalle(ficha):
    return reverse("fichas:detalle", args=[ficha.pk])


@pytest.fixture
def cliente(client, ana):
    """El cliente con la sesión de Ana iniciada."""
    client.force_login(ana, backend=BACKEND_MODELO)
    return client


# El botón en la ficha


def test_la_ficha_disponible_se_puede_marcar(cliente):
    ficha = hacer_ficha()

    html = cliente.get(detalle(ficha)).content.decode()

    assert url("marcar", ficha) in html
    assert url("desmarcar", ficha) not in html


def test_la_ficha_marcada_se_puede_desmarcar(cliente, ana):
    ficha = hacer_ficha()
    servicios.marcar(ana, ficha)

    html = cliente.get(detalle(ficha)).content.decode()

    assert url("desmarcar", ficha) in html
    assert url("marcar", ficha) not in html


def test_un_visitante_no_ve_el_boton(client):
    ficha = hacer_ficha()

    assert url("marcar", ficha) not in client.get(detalle(ficha)).content.decode()


# Marcar y desmarcar


def test_marcar_vuelve_a_la_ficha_y_lo_confirma(cliente, ana):
    ficha = hacer_ficha()

    respuesta = cliente.post(url("marcar", ficha), follow=True)

    assert servicios.es_favorita(ana, ficha)
    assert respuesta.redirect_chain[0][0] == f"{detalle(ficha)}?favorita=1"
    assert "Te vamos a avisar si cambia de estado" in respuesta.content.decode()


def test_si_dejo_de_estar_disponible_lo_explica(cliente):
    ficha = hacer_ficha(estado=FichaAnimal.Estado.REGISTRADO)

    respuesta = cliente.post(url("marcar", ficha), follow=True)

    assert servicios.MENSAJE_NO_PUEDE in respuesta.content.decode()
    assert not Favorito.objects.exists()


def test_una_ficha_privada_ajena_no_se_encuentra(cliente):
    assert cliente.post(url("marcar", hacer_ficha(es_privada=True))).status_code == 404


def test_desmarcar_vuelve_a_la_lista(cliente, ana):
    ficha = hacer_ficha()
    servicios.marcar(ana, ficha)

    respuesta = cliente.post(url("desmarcar", ficha), follow=True)

    assert respuesta.redirect_chain[0][0] == f"{reverse(LISTA)}?hecho=desmarcada"
    assert "Ya no te vamos a avisar" in respuesta.content.decode()
    assert not Favorito.objects.exists()


@pytest.mark.parametrize("accion", ["marcar", "desmarcar"])
def test_solo_aceptan_post(cliente, accion):
    assert cliente.get(url(accion, hacer_ficha())).status_code == 405


@pytest.mark.parametrize("accion", ["marcar", "desmarcar"])
def test_un_visitante_no_puede(client, accion):
    respuesta = client.post(url(accion, hacer_ficha()))

    assert reverse("cuentas:login") in respuesta.url


# La lista


def test_la_lista_muestra_solo_las_propias_con_su_estado(cliente, ana, beto):
    servicios.marcar(ana, hacer_ficha(nombre="Lola", estado=FichaAnimal.Estado.EN_TRANSITO))
    servicios.marcar(beto, hacer_ficha(nombre="Rocco"))

    html = cliente.get(reverse(LISTA)).content.decode()

    assert "Lola" in html
    assert "En tránsito" in html
    assert "Rocco" not in html


def test_la_lista_no_muestra_una_ficha_que_paso_a_ser_privada(cliente, ana):
    ficha = hacer_ficha()
    servicios.marcar(ana, ficha)
    FichaAnimal.objects.filter(pk=ficha.pk).update(es_privada=True)

    assert "Lola" not in cliente.get(reverse(LISTA)).content.decode()


def test_la_lista_vacia_lo_avisa(cliente):
    assert "Todavía no marcaste ninguna mascota." in cliente.get(reverse(LISTA)).content.decode()


def test_un_visitante_va_al_ingreso(client):
    assert reverse("cuentas:login") in client.get(reverse(LISTA)).url


def test_el_menu_enlaza_a_mis_favoritas(cliente):
    assert reverse(LISTA) in cliente.get(reverse("core:inicio")).content.decode()
