from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import EstadoCuenta, Rol, Sancion, Usuario

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


def entrar_al_panel(client):
    return client.get(reverse("panel:inicio"))


def test_la_direccion_es_panel():
    assert reverse("panel:inicio") == "/panel/"


def test_un_visitante_va_al_ingreso(client):
    respuesta = entrar_al_panel(client)

    assert respuesta.status_code == 302
    assert reverse("cuentas:login") in respuesta["Location"]


def test_un_registrado_no_lo_ve(client):
    client.force_login(crear("ana@example.com", "Ana"), backend=BACKEND_MODELO)

    assert entrar_al_panel(client).status_code == 404


@pytest.mark.parametrize("rol", [Rol.MODERADOR, Rol.ADMINISTRADOR])
def test_moderadores_y_administradores_entran(client, rol):
    client.force_login(crear("mod@example.com", "Mod", rol), backend=BACKEND_MODELO)

    respuesta = entrar_al_panel(client)

    assert respuesta.status_code == 200
    assert "Panel de moderación" in respuesta.content.decode()


def test_un_moderador_suspendido_no_entra(client):
    moderador = crear("mod@example.com", "Mod", Rol.MODERADOR)
    Sancion.objects.create(
        usuario=moderador,
        email_hash=moderador.email_hash,
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Prueba",
        fin=timezone.now() + timedelta(days=7),
    )
    client.force_login(moderador, backend=BACKEND_MODELO)

    assert entrar_al_panel(client).status_code == 403
