from datetime import timedelta

import pytest
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone
from model_bakery import baker

from apps.cuentas.models import Sancion
from apps.fichas import permisos
from apps.fichas.models import FichaAnimal

pytestmark = pytest.mark.django_db


def suspender(usuario, **campos):
    datos = {"tipo": Sancion.Tipo.PERMANENTE, "fin": None, **campos}
    return Sancion.objects.create(
        usuario=usuario, email_hash=usuario.email_hash, motivo="Prueba", **datos
    )


def test_decide_el_cuidador_y_no_el_moderador(ana, beto, moderador):
    ficha = baker.make(FichaAnimal, responsable=ana, cuidador=beto)

    assert permisos.decide_por_la_ficha(beto, ficha)
    assert not permisos.decide_por_la_ficha(ana, ficha)
    assert not permisos.decide_por_la_ficha(moderador, ficha)


def test_sin_cuidador_decide_el_responsable(ana, moderador):
    ficha = baker.make(FichaAnimal, responsable=ana, cuidador=None)

    assert permisos.decide_por_la_ficha(ana, ficha)
    assert not permisos.decide_por_la_ficha(moderador, ficha)


def test_sin_nadie_a_cargo_decide_un_moderador(ana, moderador):
    ficha = baker.make(FichaAnimal, responsable=None, cuidador=None)

    assert permisos.decide_por_la_ficha(moderador, ficha)
    assert not permisos.decide_por_la_ficha(ana, ficha)


def test_si_el_cuidador_esta_suspendido_decide_un_moderador(ana, beto, moderador):
    ficha = baker.make(FichaAnimal, responsable=ana, cuidador=beto)
    suspender(beto)

    assert permisos.a_cargo_suspendido(ficha)
    assert permisos.decide_por_la_ficha(moderador, ficha)
    assert not permisos.decide_por_la_ficha(beto, ficha)
    assert not permisos.decide_por_la_ficha(ana, ficha)


def test_si_el_responsable_sin_cuidador_esta_suspendido_decide_un_moderador(ana, moderador):
    ficha = baker.make(FichaAnimal, responsable=ana, cuidador=None)
    suspender(ana)

    assert permisos.decide_por_la_ficha(moderador, ficha)
    assert not permisos.decide_por_la_ficha(ana, ficha)


def test_si_solo_el_responsable_esta_suspendido_sigue_decidiendo_el_cuidador(ana, beto, moderador):
    ficha = baker.make(FichaAnimal, responsable=ana, cuidador=beto)
    suspender(ana)

    assert not permisos.a_cargo_suspendido(ficha)
    assert permisos.decide_por_la_ficha(beto, ficha)
    assert not permisos.decide_por_la_ficha(moderador, ficha)


def test_una_suspension_vencida_o_levantada_no_cuenta(ana, beto, moderador):
    ficha = baker.make(FichaAnimal, responsable=ana, cuidador=beto)
    ahora = timezone.now()
    suspender(
        beto,
        tipo=Sancion.Tipo.TEMPORAL,
        inicio=ahora - timedelta(days=10),
        fin=ahora - timedelta(days=3),
    )
    suspender(beto, revocada_en=ahora, revocada_por=moderador)

    assert not permisos.a_cargo_suspendido(ficha)
    assert permisos.decide_por_la_ficha(beto, ficha)
    assert not permisos.decide_por_la_ficha(moderador, ficha)


def test_un_visitante_nunca_decide():
    ficha = baker.make(FichaAnimal, responsable=None, cuidador=None)

    assert not permisos.decide_por_la_ficha(AnonymousUser(), ficha)
