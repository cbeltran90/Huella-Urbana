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


def sancionar(usuario, aplicada_por, dias=None, **campos):
    tipo = Sancion.Tipo.TEMPORAL if dias is not None else Sancion.Tipo.PERMANENTE
    fin = timezone.now() + timedelta(days=dias) if dias is not None else None
    return Sancion.objects.create(
        usuario=usuario,
        email_hash=usuario.email_hash,
        tipo=tipo,
        motivo=f"Motivo de {usuario.nombre_usuario}",
        fin=fin,
        aplicada_por=aplicada_por,
        **campos,
    )


@pytest.fixture
def moderador(client):
    usuario = crear("mod@example.com", "Moderadora", Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


def listar(client):
    respuesta = client.get(reverse("panel:sanciones"))
    assert respuesta.status_code == 200
    return respuesta


def test_sin_sanciones_lo_avisa(client, moderador):
    assert "No hay sanciones vigentes." in listar(client).content.decode()


def test_lista_solo_las_vigentes(client, moderador):
    ana = crear("ana@example.com", "Ana")
    beto = crear("beto@example.com", "Beto")
    carla = crear("carla@example.com", "Carla")
    sancionar(ana, moderador, dias=7)
    sancionar(beto, moderador, dias=-1, inicio=timezone.now() - timedelta(days=8))
    sancionar(carla, moderador, dias=7, revocada_en=timezone.now(), revocada_por=moderador)

    sanciones = list(listar(client).context["sanciones"])

    assert [sancion.usuario for sancion in sanciones] == [ana]


def test_primero_las_que_vencen_antes_y_al_final_las_permanentes(client, moderador):
    ana = crear("ana@example.com", "Ana")
    beto = crear("beto@example.com", "Beto")
    carla = crear("carla@example.com", "Carla")
    sancionar(ana, moderador)
    sancionar(beto, moderador, dias=10)
    sancionar(carla, moderador, dias=2)

    sanciones = listar(client).context["sanciones"]

    assert [sancion.usuario.nombre_usuario for sancion in sanciones] == ["Carla", "Beto", "Ana"]


def test_enlaza_a_la_cuenta_y_muestra_el_detalle(client, moderador):
    ana = crear("ana@example.com", "Ana")
    sancionar(ana, moderador)

    contenido = listar(client).content.decode()

    assert f'href="{reverse("panel:usuario", args=[ana.pk])}"' in contenido
    assert "Suspensión permanente" in contenido
    assert "Motivo de Ana" in contenido
    assert "sin fecha de fin" in contenido
    assert "La aplicó Moderadora" in contenido


def test_muestra_la_de_una_cuenta_eliminada_sin_enlace(client, moderador):
    ana = crear("ana@example.com", "Ana")
    sancion = sancionar(ana, moderador)
    Sancion.objects.filter(pk=sancion.pk).update(usuario=None)

    contenido = listar(client).content.decode()

    assert "Cuenta eliminada" in contenido
    assert reverse("panel:usuario", args=[ana.pk]) not in contenido


def test_un_usuario_comun_no_entra(client):
    client.force_login(crear("ana@example.com", "Ana"), backend=BACKEND_MODELO)

    respuesta = client.get(reverse("panel:sanciones"))

    assert respuesta.status_code == 404
