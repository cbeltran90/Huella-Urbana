from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.estadisticas.servicios import puede_consultar

pytestmark = pytest.mark.django_db


def test_deja_una_organizacion_que_consulta_las_estadisticas():
    for _ in range(2):
        call_command("cargar_demo_estadisticas", stdout=StringIO())

    refugio = get_user_model().objects.get()
    assert refugio.email == "refugio@demo.huella.test"
    assert refugio.check_password("demo-huella-2026")
    assert puede_consultar(refugio)


def test_la_demo_completa_la_incluye():
    call_command("cargar_demo", stdout=StringIO())

    assert get_user_model().objects.filter(email="refugio@demo.huella.test").exists()
