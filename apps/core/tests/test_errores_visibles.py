import pytest
from django.contrib.staticfiles import finders
from django.urls import reverse


def test_el_script_de_errores_existe():
    assert finders.find("js/errores.js") is not None


@pytest.mark.django_db
def test_todas_las_paginas_cargan_el_script_de_errores_despues_de_alpine(client):
    html = client.get(reverse("core:inicio")).content.decode()

    assert "js/errores.js" in html
    assert html.index("alpine.min.js") < html.index("js/errores.js")