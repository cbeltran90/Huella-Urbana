import json

import pytest
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Usuario
from apps.notificaciones import suscripciones
from apps.notificaciones.models import SuscripcionPush

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
ENDPOINT = "https://push.example.com/abc123"
SUSCRIBIR = reverse("notificaciones:push_suscribir")
DESUSCRIBIR = reverse("notificaciones:push_desuscribir")

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )


def datos(endpoint=ENDPOINT, p256dh="clave-p256", auth="clave-auth"):
    return {"endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}}


def enviar(client, url, cuerpo):
    return client.post(url, json.dumps(cuerpo), content_type="application/json")


# --- Servicio ---


def test_registrar_guarda_el_dispositivo():
    ana = crear_usuario("ana")

    suscripcion = suscripciones.registrar_suscripcion(ana, datos())

    assert suscripcion.usuario == ana
    assert suscripcion.endpoint == ENDPOINT
    assert suscripcion.clave_p256dh == "clave-p256"
    assert suscripcion.clave_auth == "clave-auth"


def test_registrar_dos_veces_actualiza_las_claves_sin_duplicar():
    ana = crear_usuario("ana")
    suscripciones.registrar_suscripcion(ana, datos())

    suscripciones.registrar_suscripcion(ana, datos(auth="otra-auth"))

    assert SuscripcionPush.objects.get().clave_auth == "otra-auth"


def test_el_mismo_navegador_con_otra_cuenta_pasa_a_la_nueva():
    ana, beto = crear_usuario("ana"), crear_usuario("beto")
    suscripciones.registrar_suscripcion(ana, datos())

    suscripciones.registrar_suscripcion(beto, datos())

    assert SuscripcionPush.objects.get().usuario == beto


@pytest.mark.parametrize(
    "cuerpo",
    [
        None,
        {},
        {"endpoint": ENDPOINT},
        datos(endpoint=""),
        datos(endpoint="http://push.example.com/abc"),
        datos(p256dh=""),
        datos(auth=None),
        datos(endpoint="https://" + "a" * 1000),
    ],
)
def test_datos_invalidos_no_registran_nada(cuerpo):
    with pytest.raises(suscripciones.SuscripcionInvalida):
        suscripciones.registrar_suscripcion(crear_usuario("ana"), cuerpo)
    assert not SuscripcionPush.objects.exists()


def test_quitar_borra_el_dispositivo_propio():
    ana = crear_usuario("ana")
    suscripciones.registrar_suscripcion(ana, datos())

    assert suscripciones.quitar_suscripcion(ana, ENDPOINT) is True
    assert not SuscripcionPush.objects.exists()


def test_no_se_puede_quitar_el_dispositivo_de_otro():
    ana, beto = crear_usuario("ana"), crear_usuario("beto")
    suscripciones.registrar_suscripcion(ana, datos())

    assert suscripciones.quitar_suscripcion(beto, ENDPOINT) is False
    assert SuscripcionPush.objects.exists()


# --- Vistas ---


def test_suscribir_desde_el_navegador_responde_201(client):
    ana = crear_usuario("ana")
    client.force_login(ana, backend=BACKEND_MODELO)

    respuesta = enviar(client, SUSCRIBIR, datos())

    assert respuesta.status_code == 201
    assert SuscripcionPush.objects.get().usuario == ana


def test_suscribir_con_datos_invalidos_responde_400_con_el_mensaje(client):
    client.force_login(crear_usuario("ana"), backend=BACKEND_MODELO)

    respuesta = enviar(client, SUSCRIBIR, {"endpoint": ENDPOINT})

    assert respuesta.status_code == 400
    assert respuesta.json()["error"] == suscripciones.MENSAJE_DATOS_INVALIDOS


def test_suscribir_con_un_cuerpo_que_no_es_json_responde_400(client):
    client.force_login(crear_usuario("ana"), backend=BACKEND_MODELO)

    respuesta = client.post(SUSCRIBIR, "esto no es json", content_type="application/json")

    assert respuesta.status_code == 400


def test_desuscribir_quita_el_dispositivo(client):
    ana = crear_usuario("ana")
    suscripciones.registrar_suscripcion(ana, datos())
    client.force_login(ana, backend=BACKEND_MODELO)

    respuesta = enviar(client, DESUSCRIBIR, {"endpoint": ENDPOINT})

    assert respuesta.status_code == 200
    assert not SuscripcionPush.objects.exists()


def test_desuscribir_sin_endpoint_responde_bien_y_no_borra_nada(client):
    ana = crear_usuario("ana")
    suscripciones.registrar_suscripcion(ana, datos())
    client.force_login(ana, backend=BACKEND_MODELO)

    assert enviar(client, DESUSCRIBIR, {}).status_code == 200
    assert SuscripcionPush.objects.exists()


@pytest.mark.parametrize("url", [SUSCRIBIR, DESUSCRIBIR])
def test_sin_sesion_va_al_ingreso(client, url):
    respuesta = enviar(client, url, datos())

    assert respuesta.status_code == 302
    assert respuesta.url.startswith("/cuentas/ingresar/")
    assert not SuscripcionPush.objects.exists()


@pytest.mark.parametrize("url", [SUSCRIBIR, DESUSCRIBIR])
def test_con_get_responde_405(client, url):
    client.force_login(crear_usuario("ana"), backend=BACKEND_MODELO)

    assert client.get(url).status_code == 405
