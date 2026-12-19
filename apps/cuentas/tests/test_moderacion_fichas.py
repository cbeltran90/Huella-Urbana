import pytest
from django.urls import reverse

from apps.adopcion import eleccion as eleccion_adopcion
from apps.cuentas.models import EstadoCuenta, Rol, Sancion, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito import eleccion as eleccion_transito

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"

Estado = FichaAnimal.Estado

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


def suspender(usuario):
    return Sancion.objects.create(
        usuario=usuario,
        email_hash=usuario.email_hash,
        tipo=Sancion.Tipo.PERMANENTE,
        motivo="Prueba",
    )


def ficha(nombre, estado=Estado.EN_ADOPCION, **campos):
    return FichaAnimal.objects.create(nombre=nombre, especie="perro", estado=estado, **campos)


@pytest.fixture
def moderador(client):
    usuario = crear("mod@example.com", "Moderadora", Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def ana():
    return crear("ana@example.com", "Ana")


@pytest.fixture
def beto():
    return crear("beto@example.com", "Beto")


def listado(client):
    return client.get(reverse("cuentas:moderacion_fichas")).content.decode()


def test_lista_las_fichas_en_curso_de_cuentas_suspendidas(client, moderador, ana, beto):
    suspender(ana)
    ficha("Bruno", cuidador=ana)
    ficha("Luna", estado=Estado.SIN_RESPONSABLE, responsable=ana)
    ficha("Toby", cuidador=beto)
    ficha("Mora", estado=Estado.REGISTRADO, responsable=ana)

    contenido = listado(client)

    assert "Bruno" in contenido
    assert "Luna" in contenido
    assert "Toby" not in contenido
    assert "Mora" not in contenido


def test_si_el_cuidador_esta_activo_no_la_lista_aunque_el_responsable_este_suspendido(
    client, moderador, ana, beto
):
    suspender(ana)
    ficha("Bruno", responsable=ana, cuidador=beto)

    assert "Bruno" not in listado(client)


def test_sin_fichas_lo_dice(client, moderador):
    assert "No hay fichas a cargo de cuentas suspendidas." in listado(client)


def test_un_registrado_no_ve_el_listado(client, ana):
    client.force_login(ana, backend=BACKEND_MODELO)

    assert client.get(reverse("cuentas:moderacion_fichas")).status_code == 404


def test_la_busqueda_enlaza_al_listado(client, moderador):
    contenido = client.get(reverse("cuentas:moderacion_usuarios")).content.decode()

    assert reverse("cuentas:moderacion_fichas") in contenido


def test_la_pagina_de_la_cuenta_suspendida_muestra_sus_fichas(client, moderador, ana):
    suspender(ana)
    ficha("Bruno", cuidador=ana)

    contenido = client.get(reverse("cuentas:moderacion_usuario", args=[ana.pk])).content.decode()

    assert "Fichas que atiende un moderador" in contenido
    assert "Bruno" in contenido


def test_un_moderador_elige_hogar_y_adoptante_si_el_cuidador_esta_suspendido(moderador, ana):
    bruno = ficha("Bruno", cuidador=ana)
    assert not eleccion_transito.puede_elegir(moderador, bruno)
    assert not eleccion_adopcion.puede_elegir(moderador, bruno)

    suspender(ana)

    assert eleccion_transito.puede_elegir(moderador, bruno)
    assert eleccion_adopcion.puede_elegir(moderador, bruno)
