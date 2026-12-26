from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.contenidos import caniles
from apps.contenidos.models import ContactoUtil, ContenidoInformativo, EstadoCanil

pytestmark = pytest.mark.django_db


def test_deja_a_zoonosis_con_el_estado_de_los_caniles():
    for _ in range(2):
        call_command("cargar_demo_contenidos", stdout=StringIO())

    zoonosis = get_user_model().objects.get(email="zoonosis@demo.huella.test")
    assert zoonosis.check_password("demo-huella-2026")
    assert caniles.puede_actualizar(zoonosis)
    assert EstadoCanil.objects.get().actualizado_por == zoonosis


def test_deja_un_directorio_con_zoonosis_y_sin_repetir():
    for _ in range(2):
        call_command("cargar_demo_contenidos", stdout=StringIO())

    assert ContactoUtil.objects.filter(tipo=ContactoUtil.Tipo.ZOONOSIS).count() == 1
    nombres = list(ContactoUtil.objects.values_list("nombre", flat=True))
    assert len(nombres) == len(set(nombres)) == 4


def test_deja_una_novedad_un_evento_y_una_alerta_sin_repetir():
    for _ in range(2):
        call_command("cargar_demo_contenidos", stdout=StringIO())

    assert ContenidoInformativo.objects.filter(tipo="novedad").count() == 1
    assert not ContenidoInformativo.objects.get(tipo="evento").ya_paso
    assert not ContenidoInformativo.objects.get(tipo="alerta").vencida


def test_la_demo_completa_los_incluye():
    call_command("cargar_demo", stdout=StringIO())

    assert caniles.estado_actual() is not None
    assert ContactoUtil.objects.exists()
