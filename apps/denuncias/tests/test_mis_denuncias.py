from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import EstadoCuenta, Usuario
from apps.denuncias.models import DenunciaMaltrato

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
PUNTO = Point(-68.3, -54.8, srid=4326)

pytestmark = pytest.mark.django_db


def crear(email, nombre):
    return Usuario.objects.create_user(email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA)


@pytest.fixture
def ana(client):
    usuario = crear("ana@example.com", "Ana")
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


def denuncia(usuario, descripcion, dias_atras=0, **campos):
    return DenunciaMaltrato.objects.create(
        usuario=usuario,
        descripcion=descripcion,
        ubicacion=PUNTO,
        fecha=timezone.now() - timedelta(days=dias_atras),
        **campos,
    )


def listado(client):
    return client.get(reverse("denuncias:mis_denuncias"))


def test_un_visitante_va_al_ingreso(client):
    respuesta = listado(client)

    assert respuesta.status_code == 302
    assert reverse("cuentas:login") in respuesta["Location"]


def test_muestra_solo_las_propias_de_la_mas_nueva_a_la_mas_vieja(client, ana):
    vieja = denuncia(ana, "Perro atado", dias_atras=5)
    nueva = denuncia(ana, "Gato encerrado", dias_atras=1)
    ajena = denuncia(crear("beto@example.com", "Beto"), "Caballo sin agua")

    respuesta = listado(client)

    assert list(respuesta.context["denuncias"]) == [nueva, vieja]
    contenido = respuesta.content.decode()
    assert reverse("denuncias:detalle", args=[vieja.pk]) in contenido
    assert reverse("denuncias:detalle", args=[ajena.pk]) not in contenido


def test_muestra_el_estado_y_el_codigo(client, ana):
    denuncia(ana, "Perro atado")
    denuncia(ana, "Gato encerrado", envio_declarado=True, codigo_seguimiento="CAV-7")

    contenido = listado(client).content.decode()

    assert "Sin enviar" in contenido
    assert "Enviada" in contenido
    assert "Código: CAV-7" in contenido


def test_acorta_las_descripciones_largas(client, ana):
    denuncia(ana, "A" * 200)

    assert "A" * 200 not in listado(client).content.decode()


def test_sin_denuncias_lo_dice(client, ana):
    assert "Todavía no hiciste ninguna denuncia." in listado(client).content.decode()


def test_la_denuncia_enlaza_de_vuelta_al_listado(client, ana):
    propia = denuncia(ana, "Perro atado")

    contenido = client.get(reverse("denuncias:detalle", args=[propia.pk])).content.decode()

    assert reverse("denuncias:mis_denuncias") in contenido


def test_mis_cosas_ofrece_mis_denuncias(rf, ana):
    request = rf.get("/")
    request.user = ana

    assert reverse("denuncias:mis_denuncias") in render_to_string(
        "componentes/_nav.html", request=request
    )
