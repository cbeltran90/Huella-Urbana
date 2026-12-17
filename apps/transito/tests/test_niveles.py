from datetime import timedelta

import pytest
from constance.test import override_config
from django.utils import timezone
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito import niveles
from apps.transito.models import Alojamiento, MovimientoPuntos, PerfilTransito

CLAVE = "clave-de-prueba-1"

pytestmark = pytest.mark.django_db


def crear_perfil(nombre):
    usuario = Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )
    return PerfilTransito.objects.create(
        usuario=usuario,
        especies_aceptadas="perro",
        tamano_maximo="mediano",
        duracion_maxima_dias=30,
        cupo_declarado=2,
    )


def sumar(perfil, puntos):
    """Un movimiento por tránsito completado (cada uno necesita su alojamiento)."""
    hoy = timezone.localdate()
    alojamiento = Alojamiento.objects.create(
        ficha=baker.make(FichaAnimal, especie="perro"),
        hogar=perfil,
        fecha_ingreso=hoy - timedelta(days=10),
        fecha_fin_prevista=hoy,
        fecha_fin_real=hoy,
        motivo_fin=Alojamiento.MotivoFin.ADOPCION,
    )
    MovimientoPuntos.objects.create(
        hogar=perfil,
        concepto=MovimientoPuntos.Concepto.TRANSITO_COMPLETADO,
        puntos=puntos,
        alojamiento=alojamiento,
    )


def test_sin_movimientos_el_puntaje_es_cero_y_el_nivel_bronce():
    perfil = crear_perfil("ana")

    assert niveles.puntaje(perfil) == 0
    assert niveles.nivel(niveles.puntaje(perfil)) == niveles.BRONCE


def test_el_puntaje_es_la_suma_de_los_movimientos():
    perfil = crear_perfil("ana")
    sumar(perfil, 30)
    sumar(perfil, 20)

    assert niveles.puntaje(perfil) == 50


def test_los_movimientos_de_otro_hogar_no_cuentan():
    ana, beto = crear_perfil("ana"), crear_perfil("beto")
    sumar(beto, 30)

    assert niveles.puntaje(ana) == 0


@pytest.mark.parametrize(
    ("puntos", "esperado"),
    [
        (0, niveles.BRONCE),
        (49, niveles.BRONCE),
        (50, niveles.PLATA),
        (149, niveles.PLATA),
        (150, niveles.ORO),
        (299, niveles.ORO),
        (300, niveles.PLATINO),
        (1000, niveles.PLATINO),
    ],
)
def test_el_nivel_depende_de_los_umbrales(puntos, esperado):
    assert niveles.nivel(puntos) == esperado


@override_config(NIVEL_PLATA_DESDE=10, NIVEL_ORO_DESDE=20, NIVEL_PLATINO_DESDE=30)
def test_los_umbrales_salen_de_los_parametros():
    assert niveles.nivel(9) == niveles.BRONCE
    assert niveles.nivel(10) == niveles.PLATA
    assert niveles.nivel(20) == niveles.ORO
    assert niveles.nivel(30) == niveles.PLATINO


def test_puntajes_de_varios_hogares_incluye_a_los_que_no_sumaron():
    ana, beto = crear_perfil("ana"), crear_perfil("beto")
    sumar(ana, 30)
    sumar(ana, 10)

    assert niveles.puntajes([ana, beto]) == {ana.pk: 40, beto.pk: 0}
