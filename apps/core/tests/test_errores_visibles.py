import pytest
from django.contrib.staticfiles import finders
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta

BACKEND = "django.contrib.auth.backends.ModelBackend"


@pytest.fixture
def ana(django_user_model):
    return django_user_model.objects.create_user(
        "ana@ejemplo.com", "Ana", "clave-de-prueba-1", estado_cuenta=EstadoCuenta.ACTIVA
    )


def test_el_script_de_errores_existe():
    assert finders.find("js/errores.js") is not None


@pytest.mark.django_db
def test_todas_las_paginas_cargan_el_script_de_errores_despues_de_alpine(client):
    html = client.get(reverse("core:inicio")).content.decode()

    assert "js/errores.js" in html
    assert html.index("alpine.min.js") < html.index("js/errores.js")


def campo(html, id_campo):
    """La etiqueta <input ...> completa del campo con ese id."""
    fin = html.index(f'id="{id_campo}"')
    return html[html.rindex("<input", 0, fin) : html.index(">", fin)]


@pytest.mark.django_db
def test_las_contrasenas_con_error_se_marcan_en_rojo(client):
    html = client.post(reverse("cuentas:registro"), {}).content.decode()

    assert 'aria-invalid="true"' in campo(html, "id_password1")


@pytest.mark.django_db
def test_sin_errores_no_se_marca_nada(client):
    html = client.get(reverse("cuentas:registro")).content.decode()

    assert 'aria-invalid="true"' not in html


@pytest.mark.django_db
def test_la_foto_y_el_mapa_se_marcan_en_rojo(client, ana):
    client.force_login(ana, backend=BACKEND)

    html = client.post(reverse("publicaciones:publicar_hallazgo"), {}).content.decode()

    assert 'aria-invalid="true"' in campo(html, "id_foto")
    assert "ring-2 ring-error-texto" in html  # el mapa, porque falta la ubicación
