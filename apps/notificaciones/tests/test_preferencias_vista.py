import pytest
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Usuario
from apps.notificaciones.models import Notificacion, PreferenciaNotificacion

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
URL = reverse("notificaciones:preferencias")
Tipo = Notificacion.Tipo

pytestmark = pytest.mark.django_db


@pytest.fixture
def ana(client):
    usuario = Usuario.objects.create_user(
        "ana@example.com", "Ana", CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


def desactivadas(usuario):
    return set(
        PreferenciaNotificacion.objects.filter(usuario=usuario, activa=False).values_list(
            "tipo", flat=True
        )
    )


def test_muestra_todos_los_tipos(client, ana):
    contenido = client.get(URL).content.decode()

    for _, etiqueta in Tipo.choices:
        assert etiqueta in contenido


def test_las_obligatorias_aparecen_bloqueadas(client, ana):
    contenido = client.get(URL).content.decode()

    assert contenido.count("(siempre activo)") == 2
    assert contenido.count("disabled") == 2


def test_guardar_desactiva_lo_que_no_se_tildo_y_vuelve_al_perfil(client, ana):
    respuesta = client.post(URL, {"tipos": [Tipo.FAVORITO, Tipo.NOVEDAD]})

    assert respuesta.status_code == 302
    assert respuesta.url == f"{reverse('cuentas:perfil')}?guardado=1"
    assert Tipo.FAVORITO not in desactivadas(ana)
    assert Tipo.EVENTO in desactivadas(ana)


def test_no_se_pueden_desactivar_las_obligatorias(client, ana):
    client.post(URL, {"tipos": []})

    assert Tipo.ALERTA_SANITARIA not in desactivadas(ana)
    assert Tipo.SISTEMA not in desactivadas(ana)


def test_un_tipo_inexistente_muestra_el_error_y_no_guarda(client, ana):
    respuesta = client.post(URL, {"tipos": ["chismes"]})

    assert respuesta.status_code == 200
    assert "Elegí tipos de notificación de la lista." in respuesta.content.decode()
    assert not PreferenciaNotificacion.objects.exists()


def test_al_volver_muestra_lo_que_se_guardo(client, ana):
    client.post(URL, {"tipos": [Tipo.FAVORITO]})

    contenido = client.get(URL).content.decode()

    assert f'value="{Tipo.FAVORITO}"' in contenido


def test_el_perfil_resume_cuantos_tipos_estan_desactivados(client, ana):
    perfil = reverse("cuentas:perfil")
    assert "Todas activas" in client.get(perfil).content.decode()

    activas = [t for t in Tipo.values if t not in (Tipo.EVENTO, Tipo.NOVEDAD)]
    client.post(URL, {"tipos": activas})

    contenido = client.get(perfil).content.decode()
    assert "2 tipos desactivados" in contenido
    assert URL in contenido


def test_sin_sesion_va_al_ingreso(client):
    respuesta = client.get(URL)

    assert respuesta.status_code == 302
    assert respuesta.url.startswith("/cuentas/ingresar/")
