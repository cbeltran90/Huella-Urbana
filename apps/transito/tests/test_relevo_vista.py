from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import Domicilio, EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.publicaciones.models import Publicacion
from apps.transito.models import Alojamiento, PerfilTransito

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
PUNTO = Point(-68.3040, -54.8025, srid=4326)

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )


@pytest.fixture
def lucia():
    usuario = crear_usuario("lucia")
    PerfilTransito.objects.create(
        usuario=usuario,
        especies_aceptadas="perro",
        tamano_maximo="grande",
        duracion_maxima_dias=30,
        cupo_declarado=2,
    )
    Domicilio.objects.create(usuario=usuario, ubicacion=PUNTO, ubicacion_desplazada=PUNTO)
    return usuario


@pytest.fixture
def ficha(lucia):
    ficha = FichaAnimal.objects.create(
        nombre="Toto",
        especie="perro",
        tamano="mediano",
        estado=FichaAnimal.Estado.EN_TRANSITO,
        es_privada=False,
        cuidador=lucia,
    )
    Alojamiento.objects.create(
        ficha=ficha,
        hogar=lucia.perfil_transito,
        fecha_fin_prevista=timezone.localdate() + timedelta(days=30),
    )
    return ficha


def detalle(ficha):
    return reverse("fichas:detalle", args=[ficha.pk])


def relevo_url(ficha):
    return reverse("transito:buscar_relevo", args=[ficha.pk])


def test_el_hogar_ve_el_boton_en_la_ficha(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)

    assert relevo_url(ficha) in client.get(detalle(ficha)).content.decode()


def test_otro_usuario_no_ve_el_boton(client, ficha):
    client.force_login(crear_usuario("carla"), backend=BACKEND_MODELO)

    assert relevo_url(ficha) not in client.get(detalle(ficha)).content.decode()


def test_la_pagina_ofrece_marcarla_urgente(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)

    contenido = client.get(relevo_url(ficha)).content.decode()

    assert "Marcar como urgente" in contenido
    assert 'name="urgente"' in contenido


def test_confirmar_publica_y_vuelve_a_la_ficha_con_el_aviso(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)

    respuesta = client.post(relevo_url(ficha))

    assert respuesta.status_code == 302
    assert respuesta.url == f"{detalle(ficha)}?relevo=1"
    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_ADOPCION
    contenido = client.get(respuesta.url).content.decode()
    assert "quedó publicada en adopción" in contenido
    assert relevo_url(ficha) not in contenido


def test_con_la_casilla_tildada_queda_urgente(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)

    client.post(relevo_url(ficha), {"urgente": "1"})

    publicacion = Publicacion.objects.get(ficha=ficha, tipo=Publicacion.Tipo.ADOPCION)
    assert publicacion.etiqueta_urgente is True


def test_sin_tildar_no_queda_urgente(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)

    client.post(relevo_url(ficha))

    publicacion = Publicacion.objects.get(ficha=ficha, tipo=Publicacion.Tipo.ADOPCION)
    assert publicacion.etiqueta_urgente is False


def test_otro_usuario_recibe_403(client, ficha):
    client.force_login(crear_usuario("carla"), backend=BACKEND_MODELO)

    assert client.get(relevo_url(ficha)).status_code == 403
    assert client.post(relevo_url(ficha)).status_code == 403
    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_TRANSITO


def test_si_ya_esta_en_adopcion_recibe_403(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)
    client.post(relevo_url(ficha))

    assert client.post(relevo_url(ficha)).status_code == 403


def test_un_visitante_va_al_ingreso(client, ficha):
    respuesta = client.get(relevo_url(ficha))

    assert respuesta.status_code == 302
    assert respuesta.url.startswith("/cuentas/ingresar/")
