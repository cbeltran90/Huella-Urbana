import pytest
from django.urls import reverse

from apps.busquedas.forms import MENSAJE_ESPECIE
from apps.busquedas.models import BusquedaGuardada
from apps.cuentas.models import EstadoCuenta, Usuario

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com",
        nombre.title(),
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
    )


def url_eliminar(busqueda):
    return reverse("busquedas:eliminar", args=[busqueda.pk])


@pytest.fixture
def ana(client):
    usuario = crear_usuario("ana")
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.mark.parametrize("nombre", ["mis_busquedas", "publicar"])
def test_un_visitante_va_al_ingreso(client, nombre):
    respuesta = client.get(reverse(f"busquedas:{nombre}"))

    assert respuesta.status_code == 302
    assert reverse("cuentas:login") in respuesta["Location"]


def test_publicar_guarda_la_busqueda_del_usuario(client, ana):
    respuesta = client.post(
        reverse("busquedas:publicar"),
        {"especie": "perro", "tamano": "mediano", "color": "negro"},
        follow=True,
    )

    busqueda = BusquedaGuardada.objects.get()
    assert busqueda.usuario == ana
    assert (busqueda.especie, busqueda.tamano, busqueda.color) == ("perro", "mediano", "negro")
    assert "Publicaste la búsqueda" in respuesta.content.decode()


def test_publicar_sin_especie_muestra_el_error_y_no_guarda(client, ana):
    respuesta = client.post(reverse("busquedas:publicar"), {"color": "negro"})

    assert MENSAJE_ESPECIE in respuesta.content.decode()
    assert not BusquedaGuardada.objects.exists()


def test_la_lista_muestra_solo_las_propias(client, ana):
    propia = BusquedaGuardada.objects.create(usuario=ana, especie="gato", color="gris")
    ajena = BusquedaGuardada.objects.create(usuario=crear_usuario("beto"), especie="perro")

    respuesta = client.get(reverse("busquedas:mis_busquedas"))

    contenido = respuesta.content.decode()
    assert "Gato" in contenido
    assert "gris" in contenido
    assert url_eliminar(propia) in contenido
    assert url_eliminar(ajena) not in contenido


def test_la_lista_vacia_lo_avisa(client, ana):
    respuesta = client.get(reverse("busquedas:mis_busquedas"))

    assert "Todavía no publicaste ninguna búsqueda." in respuesta.content.decode()


def test_eliminar_la_borra(client, ana):
    busqueda = BusquedaGuardada.objects.create(usuario=ana, especie="gato")

    respuesta = client.post(url_eliminar(busqueda), follow=True)

    assert not BusquedaGuardada.objects.exists()
    assert "Eliminaste la búsqueda" in respuesta.content.decode()


def test_no_se_puede_eliminar_la_de_otra_persona(client, ana):
    ajena = BusquedaGuardada.objects.create(usuario=crear_usuario("beto"), especie="gato")

    assert client.post(url_eliminar(ajena)).status_code == 404
    assert BusquedaGuardada.objects.filter(pk=ajena.pk).exists()


def test_eliminar_solo_acepta_post(client, ana):
    busqueda = BusquedaGuardada.objects.create(usuario=ana, especie="gato")

    assert client.get(url_eliminar(busqueda)).status_code == 405
    assert BusquedaGuardada.objects.exists()


def test_el_menu_enlaza_a_mis_busquedas(client, ana):
    respuesta = client.get(reverse("core:inicio"))

    assert reverse("busquedas:mis_busquedas") in respuesta.content.decode()
