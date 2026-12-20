import pytest
from constance.test import override_config
from django.contrib.gis.geos import Point
from django.template import Context, Template
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.denuncias.models import DenunciaMaltrato

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
FORMULARIO = "https://www.ushuaia.gob.ar/atencion-vecino"

Canal = DenunciaMaltrato.Canal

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


def elegir(client, denuncia, canal):
    return client.post(reverse("denuncias:elegir_canal", args=[denuncia.pk]), {"canal": canal})


def test_whatsapp_guarda_el_canal_y_abre_el_chat_con_el_mensaje(client, denuncia):
    respuesta = elegir(client, denuncia, "whatsapp")

    denuncia.refresh_from_db()
    assert denuncia.canal == Canal.WHATSAPP
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith(
        "https://wa.me/5492901607236?text=Denuncia%20de%20maltrato"
    )


def test_formulario_guarda_el_canal_y_abre_el_formulario(client, denuncia):
    respuesta = elegir(client, denuncia, "formulario")

    denuncia.refresh_from_db()
    assert denuncia.canal == Canal.FORMULARIO
    assert respuesta["Location"] == FORMULARIO


def test_queda_el_ultimo_canal_elegido(client, denuncia):
    elegir(client, denuncia, "whatsapp")
    elegir(client, denuncia, "formulario")

    denuncia.refresh_from_db()
    assert denuncia.canal == Canal.FORMULARIO


def test_un_canal_desconocido_no_guarda_nada(client, denuncia):
    respuesta = elegir(client, denuncia, "telegram")

    denuncia.refresh_from_db()
    assert denuncia.canal == ""
    assert respuesta["Location"] == reverse("denuncias:detalle", args=[denuncia.pk])


@override_config(CAV_WHATSAPP="")
def test_un_canal_sin_cargar_no_guarda_nada(client, denuncia):
    respuesta = elegir(client, denuncia, "whatsapp")

    denuncia.refresh_from_db()
    assert denuncia.canal == ""
    assert respuesta["Location"] == reverse("denuncias:detalle", args=[denuncia.pk])


@pytest.mark.parametrize("rol", [Rol.REGISTRADO, Rol.MODERADOR])
def test_solo_el_autor_elige_el_canal(client, denuncia, rol):
    client.force_login(crear("otra@example.com", "Otra", rol), backend=BACKEND_MODELO)

    assert elegir(client, denuncia, "whatsapp").status_code == 404
    denuncia.refresh_from_db()
    assert denuncia.canal == ""


def test_solo_acepta_post(client, denuncia):
    url = reverse("denuncias:elegir_canal", args=[denuncia.pk])

    assert client.get(url).status_code == 405


def test_la_denuncia_muestra_el_canal_elegido(client, denuncia):
    elegir(client, denuncia, "formulario")

    contenido = client.get(reverse("denuncias:detalle", args=[denuncia.pk])).content.decode()

    assert "Canal elegido: Formulario web del CAV" in contenido
    assert f'action="{reverse("denuncias:elegir_canal", args=[denuncia.pk])}"' in contenido


def test_con_url_canal_los_botones_envian_el_canal_por_post():
    plantilla = Template("{% load canales_cav %}{% canales_cav 'Texto' url_canal='/x/' %}")

    html = plantilla.render(Context({"csrf_token": "token-123"}))

    assert html.count('action="/x/"') == 2
    assert 'value="whatsapp"' in html
    assert 'value="formulario"' in html
    assert "https://wa.me/" not in html
