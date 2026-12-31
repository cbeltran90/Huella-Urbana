from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito.models import Postulacion

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
CONTACTO = "2901-555-123"

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


def postular(usuario, ficha, tipo, estado=Postulacion.Estado.PENDIENTE, horas_atras=0):
    return Postulacion.objects.create(
        usuario=usuario,
        ficha=ficha,
        tipo=tipo,
        estado=estado,
        contacto=CONTACTO,
        fecha=timezone.now() - timedelta(hours=horas_atras),
    )


@pytest.fixture
def moderador(client):
    usuario = crear("mod@example.com", "Moderadora", Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def datos():
    ana = crear("ana@example.com", "Ana")
    lucia = crear("lucia@example.com", "Lucia")
    bruno = FichaAnimal.objects.create(nombre="Bruno", especie="perro")
    mora = FichaAnimal.objects.create(nombre="Mora", especie="gato")
    postular(ana, bruno, Postulacion.Tipo.ADOPCION, horas_atras=3)
    postular(lucia, bruno, Postulacion.Tipo.TRANSITO, Postulacion.Estado.DESCARTADA, horas_atras=2)
    postular(lucia, mora, Postulacion.Tipo.TRANSITO, Postulacion.Estado.ELEGIDA, horas_atras=1)
    return {"ana": ana, "lucia": lucia}


def listar(client, **filtros):
    respuesta = client.get(reverse("panel:postulaciones"), filtros)
    return [
        (postulacion.ficha.nombre, postulacion.usuario.nombre_usuario)
        for postulacion in respuesta.context["postulaciones"]
    ]


def test_lista_todas_de_la_mas_nueva_a_la_mas_vieja(client, moderador, datos):
    assert listar(client) == [("Mora", "Lucia"), ("Bruno", "Lucia"), ("Bruno", "Ana")]


def test_los_textos_hablan_de_mascotas(client, moderador, datos):
    contenido = client.get(reverse("panel:postulaciones")).content.decode()

    assert "Postulaciones para alojar o adoptar una mascota." in contenido
    assert "Mascota o postulante" in contenido


def test_filtra_por_tipo(client, moderador, datos):
    assert listar(client, tipo=Postulacion.Tipo.ADOPCION) == [("Bruno", "Ana")]


def test_filtra_por_estado(client, moderador, datos):
    assert listar(client, estado=Postulacion.Estado.ELEGIDA) == [("Mora", "Lucia")]


def test_busca_por_animal_o_por_postulante(client, moderador, datos):
    assert listar(client, q="mora") == [("Mora", "Lucia")]
    assert listar(client, q="ana@") == [("Bruno", "Ana")]


def test_un_filtro_que_no_existe_muestra_todas(client, moderador, datos):
    assert len(listar(client, estado="inventado")) == 3


def test_no_muestra_el_canal_de_contacto(client, moderador, datos):
    contenido = client.get(reverse("panel:postulaciones")).content.decode()

    assert CONTACTO not in contenido


def test_enlaza_a_la_cuenta_del_postulante(client, moderador, datos):
    contenido = client.get(reverse("panel:postulaciones")).content.decode()

    assert f'href="{reverse("panel:usuario", args=[datos["ana"].pk])}"' in contenido


def test_un_registrado_no_entra(client):
    client.force_login(crear("carla@example.com", "Carla"), backend=BACKEND_MODELO)

    assert client.get(reverse("panel:postulaciones")).status_code == 404
