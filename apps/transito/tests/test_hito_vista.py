from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Sancion, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito.models import Alojamiento, HitoSanitario, MovimientoPuntos, PerfilTransito

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )


def crear_hogar(nombre):
    usuario = crear_usuario(nombre)
    PerfilTransito.objects.create(
        usuario=usuario,
        especies_aceptadas="perro",
        tamano_maximo="mediano",
        duracion_maxima_dias=30,
        cupo_declarado=2,
    )
    return usuario


def alojar(hogar, **al_ingreso):
    ficha = baker.make(
        FichaAnimal, especie="perro", estado=FichaAnimal.Estado.EN_TRANSITO, cuidador=hogar
    )
    Alojamiento.objects.create(
        ficha=ficha,
        hogar=hogar.perfil_transito,
        fecha_fin_prevista=timezone.localdate() + timedelta(days=30),
        **al_ingreso,
    )
    return ficha


def detalle(ficha):
    return reverse("fichas:detalle", args=[ficha.pk])


def registrar(ficha):
    return reverse("transito:registrar_hito", args=[ficha.pk])


@pytest.fixture
def ana():
    return crear_hogar("ana")


def test_el_hogar_ve_los_botones_de_los_hitos(client, ana):
    ficha = alojar(ana)
    client.force_login(ana, backend=BACKEND_MODELO)

    contenido = client.get(detalle(ficha)).content.decode()

    assert "Hitos sanitarios" in contenido
    assert "Registrar vacunación" in contenido
    assert "Registrar desparasitación" in contenido
    assert "Registrar castración" in contenido


def test_el_responsable_que_no_es_el_hogar_no_ve_la_seccion(client, ana):
    sofia = crear_usuario("sofia")
    ficha = alojar(ana)
    ficha.responsable = sofia
    ficha.save()
    client.force_login(sofia, backend=BACKEND_MODELO)

    assert "Hitos sanitarios" not in client.get(detalle(ficha)).content.decode()


def test_registrar_suma_puntos_y_vuelve_a_la_ficha_con_el_aviso(client, ana):
    ficha = alojar(ana)
    client.force_login(ana, backend=BACKEND_MODELO)

    respuesta = client.post(registrar(ficha), {"tipo": HitoSanitario.Tipo.VACUNACION})

    assert respuesta.status_code == 302
    assert respuesta.url == f"{detalle(ficha)}?hito=10"
    ficha.refresh_from_db()
    assert ficha.vacunado is True
    contenido = client.get(respuesta.url).content.decode()
    assert "sumaste 10 puntos" in contenido
    assert "Registrar vacunación" not in contenido


def test_si_ya_estaba_cumplido_al_ingreso_avisa_que_no_suma(client, ana):
    ficha = alojar(ana, castrado_al_ingreso=True)
    client.force_login(ana, backend=BACKEND_MODELO)

    respuesta = client.post(registrar(ficha), {"tipo": HitoSanitario.Tipo.CASTRACION})

    assert respuesta.url == f"{detalle(ficha)}?hito=0"
    assert "no suma puntos" in client.get(respuesta.url).content.decode()
    assert not MovimientoPuntos.objects.exists()


def test_quien_no_es_el_hogar_recibe_403(client, ana):
    carla = crear_usuario("carla")
    ficha = alojar(ana)
    ficha.es_privada = False
    ficha.save()
    client.force_login(carla, backend=BACKEND_MODELO)

    respuesta = client.post(registrar(ficha), {"tipo": HitoSanitario.Tipo.VACUNACION})

    assert respuesta.status_code == 403
    assert not HitoSanitario.objects.exists()


def test_un_tipo_inexistente_recibe_403(client, ana):
    ficha = alojar(ana)
    client.force_login(ana, backend=BACKEND_MODELO)

    assert client.post(registrar(ficha), {"tipo": "antirrabica"}).status_code == 403


def test_un_hogar_suspendido_no_puede_registrar(client, ana):
    ficha = alojar(ana)
    Sancion.objects.create(
        usuario=ana,
        email_hash="hash",
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Prueba",
        fin=timezone.now() + timedelta(days=7),
    )
    client.force_login(ana, backend=BACKEND_MODELO)

    respuesta = client.post(registrar(ficha), {"tipo": HitoSanitario.Tipo.VACUNACION})

    assert respuesta.status_code == 403
    assert not HitoSanitario.objects.exists()


def test_un_visitante_va_al_ingreso(client, ana):
    ficha = alojar(ana)

    respuesta = client.post(registrar(ficha), {"tipo": HitoSanitario.Tipo.VACUNACION})

    assert respuesta.status_code == 302
    assert respuesta.url.startswith("/cuentas/ingresar/")


def test_con_get_no_registra_nada(client, ana):
    ficha = alojar(ana)
    client.force_login(ana, backend=BACKEND_MODELO)

    assert client.get(registrar(ficha)).status_code == 405
    assert not HitoSanitario.objects.exists()
