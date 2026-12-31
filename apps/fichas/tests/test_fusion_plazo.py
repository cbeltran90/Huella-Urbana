from datetime import timedelta

import pytest
from django.utils import timezone
from model_bakery import baker

from apps.fichas.fusion import fusionar_fichas
from apps.fichas.models import FichaAnimal

pytestmark = pytest.mark.django_db

SIN_RESPONSABLE = FichaAnimal.Estado.SIN_RESPONSABLE


def sin_responsable(**campos):
    return baker.make(FichaAnimal, especie="perro", estado=SIN_RESPONSABLE, **campos)


def hace(dias):
    return timezone.localdate() - timedelta(days=dias)


def test_la_principal_sin_responsable_hereda_tambien_la_fecha_del_plazo(beto):
    principal = sin_responsable(responsable=None, cuidador=None, sin_responsable_desde=None)
    sobrante = sin_responsable(responsable=None, cuidador=beto, sin_responsable_desde=hace(10))

    fusionar_fichas(principal, sobrante)

    principal.refresh_from_db()
    assert principal.cuidador == beto
    assert principal.sin_responsable_desde == hace(10)


def test_si_la_sobrante_no_tenia_fecha_el_plazo_empieza_hoy(beto):
    principal = sin_responsable(responsable=None, cuidador=None, sin_responsable_desde=None)
    sobrante = baker.make(FichaAnimal, especie="perro", cuidador=beto, sin_responsable_desde=None)

    fusionar_fichas(principal, sobrante)

    principal.refresh_from_db()
    assert principal.sin_responsable_desde == timezone.localdate()


def test_la_principal_con_responsable_hereda_al_cuidador_pero_no_hay_plazo(ana, beto):
    principal = baker.make(FichaAnimal, especie="perro", responsable=ana)
    sobrante = sin_responsable(responsable=None, cuidador=beto, sin_responsable_desde=hace(10))

    fusionar_fichas(principal, sobrante)

    principal.refresh_from_db()
    assert principal.cuidador == beto
    assert principal.sin_responsable_desde is None


def test_si_la_principal_ya_tenia_cuidador_conserva_su_plazo(beto, carla):
    principal = sin_responsable(responsable=None, cuidador=carla, sin_responsable_desde=hace(3))
    sobrante = sin_responsable(responsable=None, cuidador=beto, sin_responsable_desde=hace(20))

    fusionar_fichas(principal, sobrante)

    principal.refresh_from_db()
    assert principal.cuidador == carla
    assert principal.sin_responsable_desde == hace(3)


def test_la_sobrante_queda_sin_plazo(beto):
    principal = sin_responsable(responsable=None, cuidador=None, sin_responsable_desde=None)
    sobrante = sin_responsable(responsable=None, cuidador=beto, sin_responsable_desde=hace(10))

    fusionar_fichas(principal, sobrante)

    sobrante.refresh_from_db()
    assert sobrante.sin_responsable_desde is None
