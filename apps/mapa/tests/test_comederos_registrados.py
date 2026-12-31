import pytest
from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.contrib.gis.geos import Point
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.mapa.models import ComederoBebedero

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
DATOS = {
    "tipo": "comedero",
    "descripcion": "Al lado de la garita",
    "latitud": "-54.8019",
    "longitud": "-68.3030",
}

pytestmark = pytest.mark.django_db


@pytest.fixture
def moderador(client):
    usuario = Usuario.objects.create_user(
        "moderador@ejemplo.com",
        "Moderador",
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=Rol.MODERADOR,
    )
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def comedero():
    return ComederoBebedero.objects.create(
        tipo="comedero",
        descripcion="Al lado de la garita",
        ubicacion=Point(-68.3030, -54.8019, srid=4326),
    )


def acciones():
    return LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(ComederoBebedero))


def test_registrar_un_comedero_queda_en_el_registro(client, moderador):
    client.post(reverse("panel:nuevo_comedero"), DATOS)

    [accion] = acciones()
    assert accion.action_flag == ADDITION
    assert accion.user_id == moderador.pk


def test_modificar_un_comedero_queda_en_el_registro(client, moderador, comedero):
    datos = {**DATOS, "descripcion": "Frente a la plaza"}

    client.post(reverse("panel:editar_comedero", args=[comedero.pk]), datos)

    [accion] = acciones()
    assert accion.action_flag == CHANGE
    assert accion.object_id == str(comedero.pk)


def test_eliminar_un_comedero_queda_en_el_registro(client, moderador, comedero):
    pk = comedero.pk

    client.post(reverse("panel:eliminar_comedero", args=[pk]))

    [accion] = acciones()
    assert accion.action_flag == DELETION
    assert accion.object_id == str(pk)
    assert not ComederoBebedero.objects.exists()


def test_si_el_formulario_no_vale_no_queda_nada(client, moderador):
    client.post(reverse("panel:nuevo_comedero"), {**DATOS, "latitud": ""})

    assert not acciones().exists()
