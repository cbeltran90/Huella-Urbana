import pytest
from django.contrib.staticfiles import finders
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta
from apps.publicaciones.forms import (
    MENSAJE_ESPECIE,
    MENSAJE_FOTO,
    MENSAJE_UBICACION_HALLAZGO,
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
