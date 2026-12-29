from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import EstadoCuenta, Sancion, Usuario
from apps.cuentas.views import CLAVE_SESION_ELIMINACION

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"

pytestmark = pytest.mark.django_db


@pytest.fixture
def ana(client):
    usuario = Usuario.objects.create_user(
        "ana@example.com", "Ana", CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


def suspender(usuario, tipo, fin=None):
    return Sancion.objects.create(
        usuario=usuario,
        email_hash=usuario.email_hash,
        tipo=tipo,
        motivo="Insultos en una publicación",
        fin=fin,
    )


def abrir_algo_protegido(client):
    return client.get(reverse("denuncias:denunciar"))


def test_con_la_sesion_abierta_se_la_cierra_y_ve_la_suspension(client, ana):
    fin = timezone.now() + timedelta(days=7)
    suspender(ana, Sancion.Tipo.TEMPORAL, fin=fin)

    respuesta = abrir_algo_protegido(client)

    assert respuesta.status_code == 403
    contenido = respuesta.content.decode()
    assert "Insultos en una publicación" in contenido
    assert "Cerramos tu sesión" in contenido
    assert "como cualquier visitante" not in contenido
    assert "_auth_user_id" not in client.session
    assert client.get(reverse("cuentas:perfil")).status_code == 302


def test_con_suspension_permanente_le_ofrece_eliminar_la_cuenta(client, ana):
    suspender(ana, Sancion.Tipo.PERMANENTE)

    respuesta = abrir_algo_protegido(client)

    assert reverse("cuentas:eliminar_cuenta_suspendida") in respuesta.content.decode()
    assert client.session[CLAVE_SESION_ELIMINACION]["usuario"] == ana.pk
    assert client.get(reverse("cuentas:eliminar_cuenta_suspendida")).status_code == 200


def test_con_suspension_temporal_no_ofrece_eliminar(client, ana):
    suspender(ana, Sancion.Tipo.TEMPORAL, fin=timezone.now() + timedelta(days=7))

    respuesta = abrir_algo_protegido(client)

    assert reverse("cuentas:eliminar_cuenta_suspendida") not in respuesta.content.decode()
    assert CLAVE_SESION_ELIMINACION not in client.session


def test_se_le_cierra_la_sesion_en_una_pagina_propia(client, ana):
    suspender(ana, Sancion.Tipo.TEMPORAL, fin=timezone.now() + timedelta(days=7))

    respuesta = client.get(reverse("notificaciones:mis_avisos"))

    assert respuesta.status_code == 403
    assert "Insultos en una publicación" in respuesta.content.decode()
    assert "_auth_user_id" not in client.session


def test_en_una_pagina_publica_tambien_y_despues_sigue_como_visitante(client, ana):
    suspender(ana, Sancion.Tipo.TEMPORAL, fin=timezone.now() + timedelta(days=7))

    assert client.get(reverse("core:inicio")).status_code == 403
    assert client.get(reverse("core:inicio")).status_code == 200


def test_sin_sancion_la_sesion_sigue_abierta(client, ana):
    assert client.get(reverse("notificaciones:mis_avisos")).status_code == 200
    assert "_auth_user_id" in client.session


def test_una_sancion_vencida_no_cierra_la_sesion(client, ana):
    suspender(ana, Sancion.Tipo.TEMPORAL, fin=timezone.now() - timedelta(days=1))

    assert client.get(reverse("notificaciones:mis_avisos")).status_code == 200
    assert "_auth_user_id" in client.session
