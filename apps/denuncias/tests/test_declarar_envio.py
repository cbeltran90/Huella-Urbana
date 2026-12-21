import pytest
from django.contrib.gis.geos import Point
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.denuncias.models import DenunciaMaltrato

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


@pytest.fixture
def ana(client):
    usuario = crear("ana@example.com", "Ana")
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def denuncia(ana):
    return DenunciaMaltrato.objects.create(
        usuario=ana, descripcion="Perro atado", ubicacion=Point(-68.3, -54.8, srid=4326)
    )


def declarar(client, denuncia, codigo=""):
    return client.post(
        reverse("denuncias:declarar_envio", args=[denuncia.pk]), {"codigo_seguimiento": codigo}
    )


def detalle(client, denuncia):
    return client.get(reverse("denuncias:detalle", args=[denuncia.pk])).content.decode()


def test_sin_codigo_guarda_solo_la_marca_de_enviada(client, denuncia):
    respuesta = declarar(client, denuncia)

    denuncia.refresh_from_db()
    assert respuesta["Location"].endswith("?hecho=enviada")
    assert denuncia.envio_declarado is True
    assert denuncia.codigo_seguimiento == ""


def test_con_codigo_guarda_la_marca_y_el_codigo(client, denuncia):
    declarar(client, denuncia, "  CAV-2026-0042 ")

    denuncia.refresh_from_db()
    assert denuncia.envio_declarado is True
    assert denuncia.codigo_seguimiento == "CAV-2026-0042"


def test_no_hace_falta_haber_elegido_un_canal(client, denuncia):
    declarar(client, denuncia)

    denuncia.refresh_from_db()
    assert denuncia.canal == ""
    assert denuncia.envio_declarado is True


def test_despues_se_puede_agregar_y_corregir_el_codigo(client, denuncia):
    declarar(client, denuncia)

    respuesta = declarar(client, denuncia, "CAV-1")
    declarar(client, denuncia, "CAV-2")

    denuncia.refresh_from_db()
    assert respuesta["Location"].endswith("?hecho=codigo")
    assert denuncia.codigo_seguimiento == "CAV-2"


def test_un_codigo_vacio_no_borra_el_que_habia(client, denuncia):
    declarar(client, denuncia, "CAV-1")

    declarar(client, denuncia)

    denuncia.refresh_from_db()
    assert denuncia.codigo_seguimiento == "CAV-1"
    assert denuncia.envio_declarado is True


def test_un_codigo_demasiado_largo_no_guarda_nada(client, denuncia):
    respuesta = declarar(client, denuncia, "X" * 51)

    denuncia.refresh_from_db()
    assert respuesta.status_code == 200
    assert denuncia.envio_declarado is False
    assert denuncia.codigo_seguimiento == ""


@pytest.mark.parametrize("rol", [Rol.REGISTRADO, Rol.MODERADOR])
def test_solo_el_autor_declara_el_envio(client, denuncia, rol):
    client.force_login(crear("otra@example.com", "Otra", rol), backend=BACKEND_MODELO)

    assert declarar(client, denuncia, "CAV-1").status_code == 404
    denuncia.refresh_from_db()
    assert denuncia.envio_declarado is False


def test_solo_acepta_post(client, denuncia):
    url = reverse("denuncias:declarar_envio", args=[denuncia.pk])

    assert client.get(url).status_code == 405


def test_la_pagina_ofrece_declarar_el_envio_y_despues_el_codigo(client, denuncia):
    assert "¿Ya la enviaste?" in detalle(client, denuncia)

    declarar(client, denuncia, "CAV-1")

    contenido = detalle(client, denuncia)
    assert "Enviada al CAV" in contenido
    assert "· código CAV-1" in contenido
    assert "Guardar el código" in contenido


def test_el_moderador_ve_el_codigo_pero_no_el_formulario(client, denuncia):
    declarar(client, denuncia, "CAV-1")
    client.force_login(crear("mod@example.com", "Mod", Rol.MODERADOR), backend=BACKEND_MODELO)

    contenido = detalle(client, denuncia)

    assert "· código CAV-1" in contenido
    assert "Guardar el código" not in contenido
