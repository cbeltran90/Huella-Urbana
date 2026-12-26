import pytest
from django.urls import reverse

from apps.contenidos import caniles
from apps.contenidos.models import EstadoCanil

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
CONSULTA = "contenidos:caniles"
ACTUALIZAR = "contenidos:actualizar_caniles"
DATOS = {"animales_en_adopcion": "12", "capacidad_recibir": "3"}

pytestmark = pytest.mark.django_db


@pytest.fixture
def entrar(client):
    def _entrar(usuario):
        client.force_login(usuario, backend=BACKEND_MODELO)
        return client

    return _entrar


# La consulta


def test_cualquiera_consulta_el_ultimo_estado(client, zoonosis):
    caniles.actualizar(zoonosis, animales_en_adopcion=40, capacidad_recibir=7)
    caniles.actualizar(zoonosis, animales_en_adopcion=12, capacidad_recibir=3)

    respuesta = client.get(reverse(CONSULTA))

    assert respuesta.status_code == 200
    html = respuesta.content.decode()
    assert "Animales en adopción" in html
    assert respuesta.context["estado"].animales_en_adopcion == 12
    assert reverse(ACTUALIZAR) not in html


def test_si_no_pueden_recibir_lo_dice(client, zoonosis):
    caniles.actualizar(zoonosis, animales_en_adopcion=12, capacidad_recibir=0)

    assert "Por ahora no pueden recibir más." in client.get(reverse(CONSULTA)).content.decode()


def test_sin_estado_cargado_lo_avisa(client):
    html = client.get(reverse(CONSULTA)).content.decode()

    assert "Zoonosis todavía no informó el estado de los caniles." in html


# Actualizar


def test_zoonosis_actualiza_y_se_publica(entrar, zoonosis):
    cliente = entrar(zoonosis)
    assert reverse(ACTUALIZAR) in cliente.get(reverse(CONSULTA)).content.decode()

    respuesta = cliente.post(reverse(ACTUALIZAR), DATOS, follow=True)

    estado = EstadoCanil.objects.get()
    assert (estado.animales_en_adopcion, estado.capacidad_recibir) == (12, 3)
    assert estado.actualizado_por == zoonosis
    assert "Actualizaste el estado de los caniles." in respuesta.content.decode()


def test_el_formulario_trae_los_valores_actuales(entrar, zoonosis):
    caniles.actualizar(zoonosis, animales_en_adopcion=12, capacidad_recibir=3)

    html = entrar(zoonosis).get(reverse(ACTUALIZAR)).content.decode()

    assert 'value="12"' in html
    assert 'value="3"' in html


def test_con_valores_invalidos_muestra_el_error_y_no_guarda(entrar, zoonosis):
    respuesta = entrar(zoonosis).post(reverse(ACTUALIZAR), {**DATOS, "capacidad_recibir": "-1"})

    assert "Ingresá un número entero entre 0 y 999" in respuesta.content.decode()
    assert not EstadoCanil.objects.exists()


@pytest.mark.parametrize("rol", ["ana", "refugio", "moderador"])
def test_los_demas_no_actualizan(request, entrar, rol):
    cliente = entrar(request.getfixturevalue(rol))

    assert cliente.get(reverse(ACTUALIZAR)).status_code == 403
    assert cliente.post(reverse(ACTUALIZAR), DATOS).status_code == 403
    assert not EstadoCanil.objects.exists()


def test_un_visitante_va_al_ingreso(client):
    assert reverse("cuentas:login") in client.get(reverse(ACTUALIZAR)).url


# El menú


def test_el_menu_lo_muestra_solo_a_quien_actualiza(entrar, ana, zoonosis, administrador):
    enlace = f'href="{reverse(CONSULTA)}"'

    assert enlace not in entrar(ana).get(reverse("core:inicio")).content.decode()
    for usuario in (zoonosis, administrador):
        assert enlace in entrar(usuario).get(reverse("core:inicio")).content.decode()
