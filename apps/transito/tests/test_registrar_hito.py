from datetime import timedelta

import pytest
from constance.test import override_config
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Sancion, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito import hitos
from apps.transito.models import Alojamiento, HitoSanitario, MovimientoPuntos, PerfilTransito

CLAVE = "clave-de-prueba-1"
Tipo = HitoSanitario.Tipo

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


def alojar(hogar, ficha=None, **al_ingreso):
    ficha = ficha or baker.make(
        FichaAnimal, especie="perro", estado=FichaAnimal.Estado.EN_TRANSITO, cuidador=hogar
    )
    alojamiento = Alojamiento.objects.create(
        ficha=ficha,
        hogar=hogar.perfil_transito,
        fecha_fin_prevista=timezone.localdate() + timedelta(days=30),
        **al_ingreso,
    )
    return ficha, alojamiento


def suspender(usuario):
    Sancion.objects.create(
        usuario=usuario,
        email_hash="hash",
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Prueba",
        fin=timezone.now() + timedelta(days=7),
    )


def puntaje(hogar):
    return sum(m.puntos for m in MovimientoPuntos.objects.filter(hogar=hogar.perfil_transito))


def test_registrar_una_vacunacion_marca_la_ficha_y_suma_puntos():
    ana = crear_hogar("ana")
    ficha, alojamiento = alojar(ana)

    movimiento = hitos.registrar_hito(ficha, Tipo.VACUNACION, ana)

    assert ficha.vacunado is True
    assert movimiento.puntos == 10
    assert movimiento.hito.alojamiento == alojamiento
    assert puntaje(ana) == 10


@pytest.mark.parametrize(
    ("tipo", "campo", "puntos"),
    [
        (Tipo.DESPARASITACION, "desparasitado", 5),
        (Tipo.VACUNACION, "vacunado", 10),
        (Tipo.CASTRACION, "castrado", 20),
    ],
)
def test_cada_hito_marca_su_dato_y_suma_sus_puntos(tipo, campo, puntos):
    ana = crear_hogar("ana")
    ficha, _ = alojar(ana)

    movimiento = hitos.registrar_hito(ficha, tipo, ana)

    assert getattr(ficha, campo) is True
    assert movimiento.puntos == puntos


@override_config(PUNTOS_CASTRACION=30)
def test_los_puntos_salen_del_parametro():
    ana = crear_hogar("ana")
    ficha, _ = alojar(ana)

    assert hitos.registrar_hito(ficha, Tipo.CASTRACION, ana).puntos == 30


def test_si_ya_estaba_cumplido_al_ingreso_actualiza_la_ficha_sin_sumar():
    ana = crear_hogar("ana")
    ficha, _ = alojar(ana, vacunado_al_ingreso=True)

    movimiento = hitos.registrar_hito(ficha, Tipo.VACUNACION, ana)

    assert movimiento is None
    assert ficha.vacunado is True
    assert ficha.hitos_sanitarios.filter(tipo=Tipo.VACUNACION).exists()
    assert puntaje(ana) == 0


def test_registrarlo_dos_veces_no_suma_de_nuevo_ni_falla():
    ana = crear_hogar("ana")
    ficha, _ = alojar(ana)
    hitos.registrar_hito(ficha, Tipo.VACUNACION, ana)

    assert hitos.registrar_hito(ficha, Tipo.VACUNACION, ana) is None
    assert ficha.hitos_sanitarios.count() == 1
    assert puntaje(ana) == 10


def test_si_otro_hogar_ya_lo_registro_no_vuelve_a_sumar():
    ana, beto = crear_hogar("ana"), crear_hogar("beto")
    ficha, alojamiento = alojar(ana)
    hitos.registrar_hito(ficha, Tipo.VACUNACION, ana)
    alojamiento.fecha_fin_real = timezone.localdate()
    alojamiento.save()
    ficha.cuidador = beto
    ficha.save()
    alojar(beto, ficha=ficha)

    assert hitos.registrar_hito(ficha, Tipo.VACUNACION, beto) is None
    assert puntaje(beto) == 0


def test_si_la_ficha_ya_lo_tenia_marcado_por_edicion_igual_suma():
    # CU-13 2C: marcarlo al editar la ficha no suma; los puntos se acreditan con el hito.
    ana = crear_hogar("ana")
    ficha, _ = alojar(ana)
    ficha.castrado = True
    ficha.save()

    assert hitos.registrar_hito(ficha, Tipo.CASTRACION, ana).puntos == 20


def test_con_la_ficha_en_adopcion_mientras_sigue_en_el_hogar_se_puede():
    ana = crear_hogar("ana")
    ficha, _ = alojar(ana)
    ficha.estado = FichaAnimal.Estado.EN_ADOPCION
    ficha.save()

    assert hitos.registrar_hito(ficha, Tipo.VACUNACION, ana).puntos == 10


def test_quien_no_es_el_hogar_no_puede():
    ana, carla = crear_hogar("ana"), crear_usuario("carla")
    ficha, _ = alojar(ana)

    with pytest.raises(hitos.HitoNoPermitido, match="Solo el hogar"):
        hitos.registrar_hito(ficha, Tipo.VACUNACION, carla)
    ficha.refresh_from_db()
    assert ficha.vacunado is False


def test_un_visitante_no_puede():
    ana = crear_hogar("ana")
    ficha, _ = alojar(ana)

    assert hitos.puede_registrar_hito(AnonymousUser(), ficha) is False


def test_con_el_alojamiento_cerrado_no_puede():
    ana = crear_hogar("ana")
    ficha, alojamiento = alojar(ana)
    alojamiento.fecha_fin_real = timezone.localdate()
    alojamiento.save()

    with pytest.raises(hitos.HitoNoPermitido):
        hitos.registrar_hito(ficha, Tipo.VACUNACION, ana)


def test_con_la_ficha_registrada_no_puede():
    ana = crear_hogar("ana")
    ficha, _ = alojar(ana)
    ficha.estado = FichaAnimal.Estado.REGISTRADO
    ficha.save()

    assert hitos.puede_registrar_hito(ana, ficha) is False


def test_un_hogar_suspendido_no_puede():
    ana = crear_hogar("ana")
    ficha, _ = alojar(ana)
    suspender(ana)

    with pytest.raises(hitos.HitoNoPermitido):
        hitos.registrar_hito(ficha, Tipo.VACUNACION, ana)
    assert puntaje(ana) == 0


def test_un_tipo_inexistente_se_rechaza():
    ana = crear_hogar("ana")
    ficha, _ = alojar(ana)

    with pytest.raises(hitos.HitoNoPermitido, match="Elegí un hito"):
        hitos.registrar_hito(ficha, "antirrabica", ana)
