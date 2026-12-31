import pytest
from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse

from apps.contenidos.models import ContactoUtil
from apps.cuentas.models import EstadoCuenta, Rol

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
DATOS = {
    "nombre": "Clínica Sur",
    "tipo": "veterinaria",
    "url": "",
    "telefono": "2901 421234",
    "whatsapp": "",
}

pytestmark = pytest.mark.django_db


@pytest.fixture
def moderador(client, django_user_model):
    usuario = django_user_model.objects.create_user(
        "moderador@ejemplo.com",
        "Moderador",
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=Rol.MODERADOR,
    )
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def contacto():
    return ContactoUtil.objects.create(
        nombre="Clínica Sur", tipo="veterinaria", telefono="2901 421234"
    )


def acciones():
    return LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(ContactoUtil))


def test_agregar_un_contacto_queda_en_el_registro(client, moderador):
    client.post(reverse("contenidos:nuevo_contacto"), DATOS)

    [accion] = acciones()
    assert accion.action_flag == ADDITION
    assert accion.user_id == moderador.pk


def test_modificar_un_contacto_queda_en_el_registro(client, moderador, contacto):
    datos = {**DATOS, "telefono": "2901 000000"}

    client.post(reverse("contenidos:editar_contacto", args=[contacto.pk]), datos)

    [accion] = acciones()
    assert accion.action_flag == CHANGE
    assert accion.object_id == str(contacto.pk)


def test_eliminar_un_contacto_queda_en_el_registro(client, moderador, contacto):
    pk = contacto.pk

    client.post(reverse("contenidos:eliminar_contacto", args=[pk]))

    [accion] = acciones()
    assert accion.action_flag == DELETION
    assert accion.object_id == str(pk)
    assert not ContactoUtil.objects.exists()
