from importlib import import_module

import pytest
from django.apps import apps as registro
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
MIGRACION = import_module("apps.cuentas.migrations.0008_admin_solo_administradores")

pytestmark = pytest.mark.django_db


def crear(rol):
    return Usuario.objects.create_user(
        f"{rol}@example.com", rol, CLAVE, rol=rol, estado_cuenta=EstadoCuenta.ACTIVA
    )


@pytest.mark.parametrize("rol", [Rol.REGISTRADO, Rol.MODERADOR])
def test_solo_el_administrador_entra_al_admin(client, rol):
    client.force_login(crear(rol), backend=BACKEND_MODELO)

    respuesta = client.get(reverse("admin:index"))

    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith(reverse("admin:login"))


def test_el_administrador_entra_al_admin(client):
    client.force_login(crear(Rol.ADMINISTRADOR), backend=BACKEND_MODELO)

    assert client.get(reverse("admin:index")).status_code == 200


def test_el_moderador_sigue_entrando_al_panel(client):
    client.force_login(crear(Rol.MODERADOR), backend=BACKEND_MODELO)

    assert client.get(reverse("panel:inicio")).status_code == 200


def test_la_migracion_saca_el_acceso_a_los_moderadores_que_ya_existian():
    moderador, administrador = crear(Rol.MODERADOR), crear(Rol.ADMINISTRADOR)
    Usuario.objects.filter(pk=moderador.pk).update(is_staff=True)

    MIGRACION.solo_administradores(registro, None)

    moderador.refresh_from_db()
    administrador.refresh_from_db()
    assert moderador.is_staff is False
    assert administrador.is_staff is True
