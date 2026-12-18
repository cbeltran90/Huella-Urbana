import pytest
from constance import settings as ajustes
from constance.forms import ConstanceForm
from constance.test import override_config
from constance.utils import get_values

from apps.denuncias import canales

pytestmark = pytest.mark.django_db


def formulario(**cambios):
    """El formulario de parámetros del panel, con los valores actuales y los cambios pedidos."""
    actuales = get_values()
    datos = {nombre: actuales[nombre] for nombre in ajustes.CONFIG}
    datos.update(cambios)
    datos["version"] = ConstanceForm(initial=actuales).initial["version"]
    return ConstanceForm(initial=actuales, data=datos)


# --- Enlaces ---


def test_whatsapp_abre_el_chat_del_cav_con_el_mensaje():
    enlace = canales.enlace_whatsapp("Perro suelto")

    assert enlace == "https://wa.me/5492901607236?text=Perro%20suelto"


def test_whatsapp_codifica_acentos_y_saltos_de_linea():
    enlace = canales.enlace_whatsapp("Denuncia de maltrato\nen Av. Maipú & 25 de Mayo")

    assert "%0A" in enlace
    assert "Maip%C3%BA" in enlace
    assert "%26" in enlace
    assert " " not in enlace


def test_whatsapp_sin_texto_abre_el_chat_vacio():
    assert canales.enlace_whatsapp("") == "https://wa.me/5492901607236"


@override_config(CAV_WHATSAPP="")
def test_sin_numero_cargado_no_hay_whatsapp():
    assert canales.enlace_whatsapp("Hola") is None


def test_el_formulario_es_el_oficial():
    assert canales.enlace_formulario() == "https://www.ushuaia.gob.ar/atencion-vecino"


@override_config(CAV_FORMULARIO_URL="")
def test_sin_formulario_cargado_no_hay_formulario():
    assert canales.enlace_formulario() is None


# --- Parámetros del panel ---


def test_los_valores_cargados_son_validos():
    assert formulario().is_valid()


@pytest.mark.parametrize("valor", ["2901-607236", "+5492901607236", "54 9 2901 607236", "123"])
def test_un_whatsapp_con_otro_formato_se_rechaza(valor):
    form = formulario(CAV_WHATSAPP=valor)

    assert not form.is_valid()
    assert "CAV_WHATSAPP" in form.errors


def test_el_whatsapp_se_puede_dejar_vacio():
    assert formulario(CAV_WHATSAPP="").is_valid()


def test_un_formulario_que_no_es_una_direccion_se_rechaza():
    form = formulario(CAV_FORMULARIO_URL="no es una dirección")

    assert not form.is_valid()
    assert "CAV_FORMULARIO_URL" in form.errors
