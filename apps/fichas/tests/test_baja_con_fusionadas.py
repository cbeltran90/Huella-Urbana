import pytest
from model_bakery import baker

from apps.fichas import servicios
from apps.fichas.models import FichaAnimal

pytestmark = pytest.mark.django_db


@pytest.fixture
def principal(ana):
    return baker.make(FichaAnimal, especie="perro", responsable=ana)


@pytest.fixture
def fusionada(ana, principal):
    return baker.make(FichaAnimal, especie="perro", responsable=ana, fusionada_en=principal)


def test_al_dar_de_baja_la_principal_se_van_tambien_las_fusionadas(principal, fusionada):
    servicios.dar_de_baja(principal)

    assert not FichaAnimal.objects.filter(pk=principal.pk).exists()
    assert not FichaAnimal.objects.filter(pk=fusionada.pk).exists()


def test_no_se_van_las_fichas_que_no_estaban_fusionadas(ana, principal, fusionada):
    otra = baker.make(FichaAnimal, especie="gato", responsable=ana)

    servicios.dar_de_baja(principal)

    assert FichaAnimal.objects.filter(pk=otra.pk).exists()


def test_dar_de_baja_la_fusionada_no_toca_a_la_principal(principal, fusionada):
    servicios.dar_de_baja(fusionada)

    assert FichaAnimal.objects.filter(pk=principal.pk).exists()


def test_la_baja_por_la_pantalla_tambien_se_las_lleva(entrar, ana, principal, fusionada):
    from django.urls import reverse

    entrar(ana).post(reverse("fichas:baja", args=[principal.pk]))

    assert not FichaAnimal.objects.filter(pk__in=[principal.pk, fusionada.pk]).exists()
