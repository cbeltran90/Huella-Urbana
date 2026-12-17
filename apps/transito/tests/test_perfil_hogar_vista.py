from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito.models import Alojamiento, MovimientoPuntos, PerfilTransito, Postulacion

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
CONTACTO = "2901-555555"

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )


def crear_hogar(nombre, **perfil):
    usuario = crear_usuario(nombre)
    datos = {
        "especies_aceptadas": "perro,gato",
        "tamano_maximo": "grande",
        "duracion_maxima_dias": 30,
        "cupo_declarado": 2,
        **perfil,
    }
    PerfilTransito.objects.create(usuario=usuario, **datos)
    return usuario


def sumar(hogar, puntos):
    hoy = timezone.localdate()
    alojamiento = Alojamiento.objects.create(
        ficha=baker.make(FichaAnimal, especie="perro"),
        hogar=hogar.perfil_transito,
        fecha_ingreso=hoy - timedelta(days=10),
        fecha_fin_prevista=hoy,
        fecha_fin_real=hoy,
        motivo_fin=Alojamiento.MotivoFin.ADOPCION,
    )
    MovimientoPuntos.objects.create(
        hogar=hogar.perfil_transito,
        concepto=MovimientoPuntos.Concepto.TRANSITO_COMPLETADO,
        puntos=puntos,
        alojamiento=alojamiento,
    )


def postular(hogar, ficha, **campos):
    datos = {
        "tipo": Postulacion.Tipo.TRANSITO,
        "estado": Postulacion.Estado.PENDIENTE,
        "contacto": CONTACTO,
        **campos,
    }
    return Postulacion.objects.create(ficha=ficha, usuario=hogar, **datos)


@pytest.fixture
def ema():
    return crear_usuario("ema")


@pytest.fixture
def ficha(ema):
    return FichaAnimal.objects.create(
        nombre="Bruno",
        especie="perro",
        tamano="mediano",
        estado=FichaAnimal.Estado.EN_ADOPCION,
        es_privada=False,
        cuidador=ema,
    )


def perfil_url(postulacion):
    return reverse("transito:perfil_hogar", args=[postulacion.pk])


def test_la_lista_de_postulantes_muestra_el_nivel_y_el_enlace(client, ema, ficha):
    ana = crear_hogar("ana")
    sumar(ana, 60)
    postulacion = postular(ana, ficha)
    client.force_login(ema, backend=BACKEND_MODELO)

    contenido = client.get(reverse("transito:elegir_hogar", args=[ficha.pk])).content.decode()

    assert "Nivel Plata · 60 puntos" in contenido
    assert perfil_url(postulacion) in contenido


def test_un_hogar_sin_puntos_es_bronce(client, ema, ficha):
    postular(crear_hogar("ana"), ficha)
    client.force_login(ema, backend=BACKEND_MODELO)

    contenido = client.get(reverse("transito:elegir_hogar", args=[ficha.pk])).content.decode()

    assert "Nivel Bronce · 0 puntos" in contenido


def test_el_perfil_muestra_nivel_preferencias_y_disponibilidad(client, ema, ficha):
    ana = crear_hogar("ana")
    sumar(ana, 160)
    postulacion = postular(ana, ficha)
    client.force_login(ema, backend=BACKEND_MODELO)

    contenido = client.get(perfil_url(postulacion)).content.decode()

    assert "Oro" in contenido
    assert "160 puntos" in contenido
    assert "Perro, Gato" in contenido
    assert "Grande" in contenido
    assert "Disponible" in contenido


def test_el_perfil_no_muestra_el_contacto(client, ema, ficha):
    postulacion = postular(crear_hogar("ana"), ficha)
    client.force_login(ema, backend=BACKEND_MODELO)

    assert CONTACTO not in client.get(perfil_url(postulacion)).content.decode()


def test_un_hogar_en_pausa_muestra_hasta_cuando(client, ema, ficha):
    reanuda = timezone.localdate() + timedelta(days=10)
    ana = crear_hogar("ana", disponibilidad=False, pausa_hasta=reanuda)
    postulacion = postular(ana, ficha)
    client.force_login(ema, backend=BACKEND_MODELO)

    contenido = client.get(perfil_url(postulacion)).content.decode()

    assert f"En pausa hasta el {reanuda:%d/%m/%Y}" in contenido


def test_quien_no_elige_recibe_404(client, ficha):
    postulacion = postular(crear_hogar("ana"), ficha)
    client.force_login(crear_usuario("carla"), backend=BACKEND_MODELO)

    assert client.get(perfil_url(postulacion)).status_code == 404


def test_el_propio_hogar_no_ve_su_perfil_desde_aca(client, ficha):
    ana = crear_hogar("ana")
    postulacion = postular(ana, ficha)
    client.force_login(ana, backend=BACKEND_MODELO)

    assert client.get(perfil_url(postulacion)).status_code == 404


def test_una_postulacion_descartada_da_404(client, ema, ficha):
    postulacion = postular(crear_hogar("ana"), ficha, estado=Postulacion.Estado.DESCARTADA)
    client.force_login(ema, backend=BACKEND_MODELO)

    assert client.get(perfil_url(postulacion)).status_code == 404


def test_una_postulacion_de_adopcion_da_404(client, ema, ficha):
    postulacion = postular(crear_usuario("carla"), ficha, tipo=Postulacion.Tipo.ADOPCION)
    client.force_login(ema, backend=BACKEND_MODELO)

    assert client.get(perfil_url(postulacion)).status_code == 404


def test_un_visitante_va_al_ingreso(client, ficha):
    postulacion = postular(crear_hogar("ana"), ficha)

    respuesta = client.get(perfil_url(postulacion))

    assert respuesta.status_code == 302
    assert respuesta.url.startswith("/cuentas/ingresar/")
