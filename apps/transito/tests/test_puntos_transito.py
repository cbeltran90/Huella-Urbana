from datetime import timedelta

import pytest
from constance.test import override_config
from django.utils import timezone
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito.models import Alojamiento, MovimientoPuntos, PerfilTransito
from apps.transito.puntos import cerrar_alojamiento

CLAVE = "clave-de-prueba-1"
MotivoFin = Alojamiento.MotivoFin

pytestmark = pytest.mark.django_db


def crear_hogar(nombre):
    usuario = Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )
    PerfilTransito.objects.create(
        usuario=usuario,
        especies_aceptadas="perro",
        tamano_maximo="mediano",
        duracion_maxima_dias=30,
        cupo_declarado=2,
    )
    return usuario


def alojar(hogar, dias):
    """Un alojamiento abierto que empezó hace "dias" días."""
    hoy = timezone.localdate()
    return Alojamiento.objects.create(
        ficha=baker.make(
            FichaAnimal, especie="perro", estado=FichaAnimal.Estado.EN_TRANSITO, cuidador=hogar
        ),
        hogar=hogar.perfil_transito,
        fecha_ingreso=hoy - timedelta(days=dias),
        fecha_fin_prevista=hoy + timedelta(days=30),
    )


def movimientos(alojamiento):
    return MovimientoPuntos.objects.filter(alojamiento=alojamiento)


@pytest.mark.parametrize("motivo", [MotivoFin.ADOPCION, MotivoFin.RELEVO])
def test_al_cumplir_el_minimo_suma_los_puntos(motivo):
    alojamiento = alojar(crear_hogar("ana"), dias=7)

    cerrado = cerrar_alojamiento(alojamiento.ficha, motivo)

    assert cerrado.fecha_fin_real == timezone.localdate()
    assert cerrado.motivo_fin == motivo
    movimiento = movimientos(alojamiento).get()
    assert movimiento.puntos == 30
    assert movimiento.concepto == MovimientoPuntos.Concepto.TRANSITO_COMPLETADO
    assert movimiento.hogar == alojamiento.hogar


def test_antes_del_minimo_se_cierra_sin_sumar():
    alojamiento = alojar(crear_hogar("ana"), dias=6)

    cerrado = cerrar_alojamiento(alojamiento.ficha, MotivoFin.ADOPCION)

    assert cerrado.fecha_fin_real == timezone.localdate()
    assert not movimientos(alojamiento).exists()


def test_devuelto_al_responsable_no_suma():
    alojamiento = alojar(crear_hogar("ana"), dias=30)

    cerrar_alojamiento(alojamiento.ficha, MotivoFin.DEVUELTO)

    assert not movimientos(alojamiento).exists()


@override_config(DIAS_MINIMOS_TRANSITO_PUNTOS=3, PUNTOS_TRANSITO_COMPLETADO=40)
def test_el_minimo_y_los_puntos_salen_de_los_parametros():
    alojamiento = alojar(crear_hogar("ana"), dias=3)

    cerrar_alojamiento(alojamiento.ficha, MotivoFin.RELEVO)

    assert movimientos(alojamiento).get().puntos == 40


def test_sin_alojamiento_abierto_no_hace_nada():
    ficha = baker.make(FichaAnimal, especie="perro")

    assert cerrar_alojamiento(ficha, MotivoFin.ADOPCION) is None
    assert not MovimientoPuntos.objects.exists()


def test_un_alojamiento_ya_cerrado_no_se_vuelve_a_cerrar_ni_suma_dos_veces():
    alojamiento = alojar(crear_hogar("ana"), dias=10)
    cerrar_alojamiento(alojamiento.ficha, MotivoFin.ADOPCION)

    assert cerrar_alojamiento(alojamiento.ficha, MotivoFin.ADOPCION) is None
    assert movimientos(alojamiento).count() == 1


def test_un_motivo_inexistente_se_rechaza_y_no_cierra():
    alojamiento = alojar(crear_hogar("ana"), dias=10)

    with pytest.raises(ValueError):
        cerrar_alojamiento(alojamiento.ficha, "mudanza")
    alojamiento.refresh_from_db()
    assert alojamiento.fecha_fin_real is None
