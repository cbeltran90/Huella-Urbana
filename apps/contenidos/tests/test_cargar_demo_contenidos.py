from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.contenidos import caniles
from apps.contenidos.models import EstadoCanil

pytestmark = pytest.mark.django_db


def test_deja_a_zoonosis_con_el_estado_de_los_caniles():
    for _ in range(2):
        call_command("cargar_demo_contenidos", stdout=StringIO())

    zoonosis = get_user_model().objects.get(email="zoonosis@demo.huella.test")
    assert zoonosis.check_password("demo-huella-2026")
    assert caniles.puede_actualizar(zoonosis)
    assert EstadoCanil.objects.get().actualizado_por == zoonosis
