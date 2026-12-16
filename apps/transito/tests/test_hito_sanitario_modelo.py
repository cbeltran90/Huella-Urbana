from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito.models import Alojamiento, HitoSanitario, MovimientoPuntos, PerfilTransito

CLAVE = "clave-de-prueba-1"

pytestmark = pytest.mark.django_db


def crear_hogar(nombre):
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


def alojar(hogar, ficha=None):
    return Alojamiento.objects.create(
        ficha=ficha or baker.make(FichaAnimal, especie="perro"),
        hogar=hogar,
        fecha_fin_prevista=timezone.localdate() + timedelta(days=30),
    )


def crear_hito(alojamiento, tipo=HitoSanitario.Tipo.VACUNACION):
    return HitoSanitario.objects.create(
        ficha=alojamiento.ficha, hogar=alojamiento.hogar, alojamiento=alojamiento, tipo=tipo
    )


def test_un_hito_se_guarda_con_la_fecha_de_hoy():
    hito = crear_hito(alojar(crear_hogar("ana")))

    assert hito.fecha == timezone.localdate()
    assert hito.ficha.hitos_sanitarios.get() == hito


def test_el_mismo_tipo_no_se_registra_dos_veces_para_una_mascota():
    alojamiento = alojar(crear_hogar("ana"))
    crear_hito(alojamiento)

    with pytest.raises(IntegrityError), transaction.atomic():
        crear_hito(alojamiento)


def test_otro_hogar_tampoco_repite_el_tipo_para_la_misma_mascota():
    primero = alojar(crear_hogar("ana"))
    crear_hito(primero)
    primero.fecha_fin_real = timezone.localdate()
    primero.save()
    segundo = alojar(crear_hogar("beto"), ficha=primero.ficha)

    with pytest.raises(IntegrityError), transaction.atomic():
        crear_hito(segundo)


def test_tipos_distintos_conviven_en_la_misma_mascota():
    alojamiento = alojar(crear_hogar("ana"))
    crear_hito(alojamiento, HitoSanitario.Tipo.VACUNACION)
    crear_hito(alojamiento, HitoSanitario.Tipo.CASTRACION)

    assert alojamiento.ficha.hitos_sanitarios.count() == 2


def test_un_movimiento_por_hito_se_guarda():
    hito = crear_hito(alojar(crear_hogar("ana")))
    movimiento = MovimientoPuntos.objects.create(
        hogar=hito.hogar,
        concepto=MovimientoPuntos.Concepto.HITO_SANITARIO,
        puntos=10,
        hito=hito,
    )

    assert hito.movimiento_puntos == movimiento


def test_un_movimiento_por_transito_completado_se_guarda():
    alojamiento = alojar(crear_hogar("ana"))
    movimiento = MovimientoPuntos.objects.create(
        hogar=alojamiento.hogar,
        concepto=MovimientoPuntos.Concepto.TRANSITO_COMPLETADO,
        puntos=30,
        alojamiento=alojamiento,
    )

    assert alojamiento.movimiento_puntos == movimiento


def test_un_movimiento_por_hito_sin_hito_no_se_guarda():
    hogar = crear_hogar("ana")

    with pytest.raises(IntegrityError), transaction.atomic():
        MovimientoPuntos.objects.create(
            hogar=hogar, concepto=MovimientoPuntos.Concepto.HITO_SANITARIO, puntos=10
        )


def test_un_movimiento_no_sale_de_un_hito_y_un_alojamiento_a_la_vez():
    hito = crear_hito(alojar(crear_hogar("ana")))

    with pytest.raises(IntegrityError), transaction.atomic():
        MovimientoPuntos.objects.create(
            hogar=hito.hogar,
            concepto=MovimientoPuntos.Concepto.HITO_SANITARIO,
            puntos=10,
            hito=hito,
            alojamiento=hito.alojamiento,
        )


def test_un_hito_no_suma_dos_veces():
    hito = crear_hito(alojar(crear_hogar("ana")))
    datos = {
        "hogar": hito.hogar,
        "concepto": MovimientoPuntos.Concepto.HITO_SANITARIO,
        "puntos": 10,
        "hito": hito,
    }
    MovimientoPuntos.objects.create(**datos)

    with pytest.raises(IntegrityError), transaction.atomic():
        MovimientoPuntos.objects.create(**datos)
