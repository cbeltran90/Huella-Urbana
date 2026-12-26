import pytest
from django import forms
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta

BACKEND = "django.contrib.auth.backends.ModelBackend"


@pytest.fixture
def ana(django_user_model):
    return django_user_model.objects.create_user(
        "ana@ejemplo.com", "Ana", "clave-de-prueba-1", estado_cuenta=EstadoCuenta.ACTIVA
    )


class Formulario(forms.Form):
    dato = forms.CharField()


def campo(html, id_campo):
    """La etiqueta <input ...> completa del campo con ese id."""
    fin = html.index(f'id="{id_campo}"')
    return html[html.rindex("<input", 0, fin) : html.index(">", fin)]


def test_el_script_de_errores_existe():
    assert finders.find("js/errores.js") is not None


@pytest.mark.django_db
def test_todas_las_paginas_cargan_el_script_de_errores_despues_de_alpine(client):
    html = client.get(reverse("core:inicio")).content.decode()

    assert "js/errores.js" in html
    assert html.index("alpine.min.js") < html.index("js/errores.js")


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


@pytest.mark.django_db
def test_el_campo_queda_conectado_con_su_mensaje_de_error(client, ana):
    client.force_login(ana, backend=BACKEND)

    html = client.post(reverse("fichas:nueva"), {}).content.decode()

    assert 'aria-describedby="id_especie_error"' in html
    assert 'id="id_especie_error"' in html


def test_el_fragmento_pone_el_id_que_espera_django():
    formulario = Formulario({})
    formulario.is_valid()

    html = render_to_string("cuentas/_errores.html", {"campo": formulario["dato"]})

    assert 'id="id_dato_error"' in html
    assert 'class="error-campo' in html


def test_el_fragmento_no_dibuja_nada_si_el_campo_no_tiene_errores():
    html = render_to_string("cuentas/_errores.html", {"campo": Formulario()["dato"]})

    assert html.strip() == ""
