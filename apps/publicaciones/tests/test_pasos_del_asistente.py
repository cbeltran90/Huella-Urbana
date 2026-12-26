import re

import pytest
from django.contrib.staticfiles import finders
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta
from apps.fichas.forms import MENSAJE_EDAD
from apps.publicaciones.forms import (
    MENSAJE_ESPECIE,
    MENSAJE_FOTO,
    MENSAJE_FOTOS,
    MENSAJE_MUCHAS_FOTOS,
    MENSAJE_TELEFONO,
    MENSAJE_UBICACION,
    MENSAJE_UBICACION_HALLAZGO,
    PATRON_EDAD,
)

BACKEND = "django.contrib.auth.backends.ModelBackend"


@pytest.fixture
def ana(django_user_model):
    return django_user_model.objects.create_user(
        "ana@ejemplo.com", "Ana", "clave-de-prueba-1", estado_cuenta=EstadoCuenta.ACTIVA
    )


def pagina(client, usuario, nombre):
    client.force_login(usuario, backend=BACKEND)
    return client.get(reverse(nombre)).content.decode()


def test_el_script_repite_los_mensajes_de_la_foto_del_servidor():
    # Si cambian en apps/imagenes/procesamiento.py, hay que cambiarlos en static/js/pasos.js.
    with open(finders.find("js/pasos.js"), encoding="utf-8") as archivo:
        script = archivo.read()

    assert "La imagen supera los 10 MB." in script
    assert "Formato no permitido (usá JPEG, PNG o WEBP)." in script


@pytest.mark.django_db
def test_el_hallazgo_revisa_cada_paso_con_los_mensajes_del_servidor(client, ana):
    html = pagina(client, ana, "publicaciones:publicar_hallazgo")

    assert "js/pasos.js" in html
    assert "revisarPaso($el.form, paso)" in html
    for paso in ("1", "2", "3"):
        assert f'data-paso="{paso}"' in html
    assert f'data-requerido="{MENSAJE_FOTO}"' in html
    assert f'data-requerido="{MENSAJE_UBICACION_HALLAZGO}"' in html
    assert f'data-requerido="{MENSAJE_ESPECIE}"' in html
    assert 'data-marcar="mapa-ubicacion"' in html


@pytest.mark.django_db
def test_el_extravio_revisa_cada_paso(client, ana):
    # Ana no tiene domicilio: el paso 3 pide la ubicación.
    html = pagina(client, ana, "publicaciones:publicar_extravio")

    assert "js/pasos.js" in html
    assert "revisarPaso($el.form, paso)" in html
    for paso in ("1", "2", "3", "4"):
        assert f'data-paso="{paso}"' in html
    assert f'data-requerido="{MENSAJE_UBICACION}"' in html
    assert f'data-requerido="{MENSAJE_ESPECIE}"' in html


@pytest.mark.django_db
def test_en_el_extravio_la_foto_es_obligatoria_solo_sin_ficha(client, ana):
    html = pagina(client, ana, "publicaciones:publicar_extravio")

    assert 'x-bind:data-requerido="(!conFicha) ?' in html
    assert f'data-requerido="{MENSAJE_FOTO}"' not in html  # no fijo: depende de la ficha


@pytest.mark.django_db
def test_la_adopcion_revisa_cada_paso(client, ana):
    # Ana no tiene domicilio: el paso 3 pide la ubicación.
    html = pagina(client, ana, "publicaciones:alta_adopcion")

    assert "js/pasos.js" in html
    assert "revisarPaso($el.form, paso)" in html
    for paso in ("1", "2", "3", "4"):
        assert f'data-paso="{paso}"' in html
    assert 'data-requerido="Este campo es obligatorio."' in html  # la especie
    assert f'data-mensaje-patron="{MENSAJE_EDAD}"' in html
    assert f'data-requerido="{MENSAJE_FOTOS}"' in html
    assert f'data-mensaje-maximo="{MENSAJE_MUCHAS_FOTOS}"' in html
    assert 'data-maximo="5"' in html
    assert f'data-requerido="{MENSAJE_UBICACION}"' in html
    assert f'data-mensaje-patron="{MENSAJE_TELEFONO}"' in html


@pytest.mark.parametrize("edad", ["0", "7", "19", "30"])
def test_el_patron_de_edad_acepta_de_0_a_30(edad):
    assert re.fullmatch(PATRON_EDAD, edad)


@pytest.mark.parametrize("edad", ["-1", "31", "100", "2.5", "dos"])
def test_el_patron_de_edad_rechaza_lo_demas(edad):
    assert not re.fullmatch(PATRON_EDAD, edad)
