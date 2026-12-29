from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import Domicilio, EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito import extension, relevo
from apps.transito.models import Alojamiento, PerfilTransito, Postulacion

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
        cupo_declarado=3,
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
    hoy = timezone.localdate()
    Alojamiento.objects.create(
        ficha=ficha,
        hogar=lucia.perfil_transito,
        fecha_ingreso=hoy - timedelta(days=20),
        fecha_fin_prevista=hoy + timedelta(days=5),
    )
    return ficha


def detalle(ficha):
    return reverse("fichas:detalle", args=[ficha.pk])


def extender_url(ficha):
    return reverse("transito:extender_plazo", args=[ficha.pk])


def en_dias(dias):
    return timezone.localdate() + timedelta(days=dias)


def test_el_hogar_ve_el_boton_en_la_ficha(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)

    assert extender_url(ficha) in client.get(detalle(ficha)).content.decode()


def test_otro_usuario_no_ve_el_boton(client, ficha):
    client.force_login(crear_usuario("carla"), backend=BACKEND_MODELO)

    assert extender_url(ficha) not in client.get(detalle(ficha)).content.decode()


def test_la_pagina_muestra_el_fin_actual_y_limita_las_fechas(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)

    contenido = client.get(extender_url(ficha)).content.decode()

    assert f"termina el {en_dias(5):%d/%m/%Y}" in contenido
    assert f'min="{en_dias(6):%Y-%m-%d}"' in contenido
    assert f'max="{en_dias(30):%Y-%m-%d}"' in contenido
    assert "Cancelar" in contenido


def test_confirmar_extiende_y_vuelve_a_la_ficha_con_la_fecha(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)

    respuesta = client.post(extender_url(ficha), {"fecha": f"{en_dias(20):%Y-%m-%d}"})

    assert respuesta.status_code == 302
    assert respuesta.url == f"{detalle(ficha)}?extendido=1"
    assert Alojamiento.objects.get(ficha=ficha).fecha_fin_prevista == en_dias(20)
    contenido = client.get(respuesta.url).content.decode()
    assert f"Extendiste el plazo hasta el {en_dias(20):%d/%m/%Y}." in contenido


def test_una_fecha_mayor_al_maximo_muestra_la_fecha_maxima(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)

    respuesta = client.post(extender_url(ficha), {"fecha": f"{en_dias(40):%Y-%m-%d}"})

    assert respuesta.status_code == 200
    assert f"La fecha no puede superar el {en_dias(30):%d/%m/%Y}." in respuesta.content.decode()
    assert Alojamiento.objects.get(ficha=ficha).fecha_fin_prevista == en_dias(5)


def test_sin_fecha_vuelve_a_pedirla(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)

    respuesta = client.post(extender_url(ficha), {"fecha": ""})

    assert respuesta.status_code == 200
    assert Alojamiento.objects.get(ficha=ficha).extensiones == 0


def test_buscando_relevo_avisa_que_las_postulaciones_para_adoptar_siguen(client, lucia, ficha):
    relevo.buscar_relevo(ficha, lucia)
    client.force_login(lucia, backend=BACKEND_MODELO)

    contenido = client.get(extender_url(ficha)).content.decode()

    assert "Las postulaciones para adoptarla siguen vigentes." in contenido


def test_en_transito_no_habla_de_postulaciones(client, lucia, ficha):
    client.force_login(lucia, backend=BACKEND_MODELO)

    contenido = client.get(extender_url(ficha)).content.decode()

    assert "siguen vigentes" not in contenido


def test_si_ya_se_eligio_a_alguien_lo_informa_sin_formulario(client, lucia, ficha):
    relevo.buscar_relevo(ficha, lucia)
    Postulacion.objects.create(
        ficha=ficha,
        usuario=crear_usuario("ana"),
        tipo=Postulacion.Tipo.ADOPCION,
        estado=Postulacion.Estado.ELEGIDA,
        contacto="2901 444444",
    )
    client.force_login(lucia, backend=BACKEND_MODELO)

    contenido = client.get(extender_url(ficha)).content.decode()

    assert extension.MENSAJE_YA_ELEGIDO in contenido
    assert 'type="date"' not in contenido


def test_otro_usuario_recibe_403(client, ficha):
    client.force_login(crear_usuario("carla"), backend=BACKEND_MODELO)

    assert client.get(extender_url(ficha)).status_code == 403


def test_un_visitante_va_al_ingreso(client, ficha):
    respuesta = client.get(extender_url(ficha))

    assert respuesta.status_code == 302
    assert respuesta.url.startswith("/cuentas/ingresar/")
