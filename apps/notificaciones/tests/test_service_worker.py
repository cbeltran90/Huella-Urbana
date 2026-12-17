import json

import pytest
from django.test import override_settings
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Usuario

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
PREFERENCIAS = reverse("notificaciones:preferencias")

pytestmark = pytest.mark.django_db


@pytest.fixture
def ana(client):
    usuario = Usuario.objects.create_user(
        "ana@example.com", "Ana", CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


def test_el_service_worker_se_sirve_desde_la_raiz_como_javascript(client):
    respuesta = client.get("/sw.js")

    assert respuesta.status_code == 200
    assert respuesta["Content-Type"].startswith("application/javascript")
    assert respuesta["Cache-Control"] == "no-cache"
    contenido = respuesta.content.decode()
    assert 'addEventListener("push"' in contenido
    assert reverse("notificaciones:mis_avisos") in contenido


def test_el_manifiesto_permite_instalar_la_aplicacion(client):
    respuesta = client.get("/manifest.webmanifest")

    assert respuesta.status_code == 200
    assert respuesta["Content-Type"].startswith("application/manifest+json")
    datos = json.loads(respuesta.content)
    assert datos["display"] == "standalone"
    assert datos["start_url"] == "/"
    assert {icono["sizes"] for icono in datos["icons"]} == {"192x192", "512x512"}


def test_las_paginas_enlazan_el_manifiesto(client):
    assert 'rel="manifest"' in client.get(reverse("core:inicio")).content.decode()


@override_settings(VAPID_PUBLIC_KEY="clave-publica-de-prueba")
def test_las_preferencias_traen_la_clave_publica_y_el_script(client, ana):
    contenido = client.get(PREFERENCIAS).content.decode()

    assert 'data-clave-publica="clave-publica-de-prueba"' in contenido
    assert reverse("notificaciones:push_suscribir") in contenido
    assert "js/push.js" in contenido
    assert "Activar en este dispositivo" in contenido


@override_settings(VAPID_PUBLIC_KEY="")
def test_sin_clave_configurada_la_pagina_igual_carga(client, ana):
    respuesta = client.get(PREFERENCIAS)

    assert respuesta.status_code == 200
    assert 'data-clave-publica=""' in respuesta.content.decode()


def test_el_service_worker_no_acepta_post(client):
    assert client.post("/sw.js").status_code == 405


@override_settings(VAPID_PUBLIC_KEY="clave-publica-de-prueba")
def test_las_preferencias_ofrecen_desactivar_el_dispositivo(client, ana):
    contenido = client.get(PREFERENCIAS).content.decode()

    assert reverse("notificaciones:push_desuscribir") in contenido
    assert "Desactivar en este dispositivo" in contenido
