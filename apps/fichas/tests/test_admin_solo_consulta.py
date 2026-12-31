import pytest
from django.urls import reverse
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.fichas.models import Coincidencia, FichaAnimal
from apps.publicaciones.tests.conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"


def entrar_como(client, rol):
    usuario = Usuario.objects.create_user(
        "adm@example.com", "Adm", CLAVE, rol=rol, estado_cuenta=EstadoCuenta.ACTIVA
    )
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def ficha(ana):
    return baker.make(FichaAnimal, especie="perro", nombre="Rex", responsable=ana)


@pytest.fixture
def coincidencia(ana, ficha):
    publicacion = hacer_publicacion(ana)
    return baker.make(Coincidencia, publicacion=publicacion, ficha=ficha)


def test_el_administrador_ve_las_fichas_y_sus_datos(client, ficha):
    entrar_como(client, Rol.ADMINISTRADOR)

    lista = client.get(reverse("admin:fichas_fichaanimal_changelist"))
    detalle = client.get(reverse("admin:fichas_fichaanimal_change", args=[ficha.pk]))

    assert lista.status_code == 200
    assert detalle.status_code == 200


def test_el_administrador_ve_las_coincidencias(client, coincidencia):
    entrar_como(client, Rol.ADMINISTRADOR)

    lista = client.get(reverse("admin:fichas_coincidencia_changelist"))
    detalle = client.get(reverse("admin:fichas_coincidencia_change", args=[coincidencia.pk]))

    assert lista.status_code == 200
    assert detalle.status_code == 200


def test_no_se_puede_agregar_una_ficha(client):
    entrar_como(client, Rol.ADMINISTRADOR)

    assert client.get(reverse("admin:fichas_fichaanimal_add")).status_code == 403


def test_no_se_puede_editar_una_ficha(client, ficha):
    entrar_como(client, Rol.ADMINISTRADOR)

    respuesta = client.post(
        reverse("admin:fichas_fichaanimal_change", args=[ficha.pk]),
        {"nombre": "Otro", "estado": "en_adopcion", "especie": "perro"},
    )

    assert respuesta.status_code == 403
    ficha.refresh_from_db()
    assert ficha.nombre == "Rex"


def test_no_se_puede_borrar_una_ficha(client, ficha):
    entrar_como(client, Rol.ADMINISTRADOR)

    respuesta = client.post(
        reverse("admin:fichas_fichaanimal_delete", args=[ficha.pk]), {"post": "yes"}
    )

    assert respuesta.status_code == 403
    assert FichaAnimal.objects.filter(pk=ficha.pk).exists()


def test_no_se_puede_editar_ni_borrar_una_coincidencia(client, coincidencia):
    entrar_como(client, Rol.ADMINISTRADOR)

    editar = client.post(
        reverse("admin:fichas_coincidencia_change", args=[coincidencia.pk]),
        {"decision_responsable": "confirmada"},
    )
    borrar = client.post(
        reverse("admin:fichas_coincidencia_delete", args=[coincidencia.pk]), {"post": "yes"}
    )

    assert editar.status_code == 403
    assert borrar.status_code == 403
    assert Coincidencia.objects.filter(pk=coincidencia.pk).exists()


def test_el_moderador_no_entra_al_admin_de_fichas(client, ficha):
    entrar_como(client, Rol.MODERADOR)

    respuesta = client.get(reverse("admin:fichas_fichaanimal_changelist"))

    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith(reverse("admin:login"))
