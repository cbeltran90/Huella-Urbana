import pytest
from constance.test import override_config
from django.template import Context, Template

pytestmark = pytest.mark.django_db

TEXTO = "Perro suelto en Av. Maipú"
URL_ENVIADO = "/publicaciones/7/enviado/"


def renderizar(texto=TEXTO, url_enviado=None):
    plantilla = Template("{% load canales_cav %}{% canales_cav texto url_enviado %}")
    contexto = Context({"texto": texto, "url_enviado": url_enviado, "csrf_token": "token-123"})
    return plantilla.render(contexto)


def test_muestra_whatsapp_con_el_mensaje_precargado():
    html = renderizar()

    assert "Enviar por WhatsApp" in html
    assert "https://wa.me/5492901607236?text=Perro%20suelto%20en%20Av.%20Maip%C3%BA" in html
    assert 'target="_blank"' in html


def test_muestra_el_formulario_con_el_texto_para_copiar():
    html = renderizar()

    assert "Ir al formulario del CAV" in html
    assert "https://www.ushuaia.gob.ar/atencion-vecino" in html
    assert f">{TEXTO}</textarea>" in html
    assert "Copiar el texto" in html


def test_sin_url_no_ofrece_ya_lo_envie():
    assert "Ya lo envié" not in renderizar()


def test_con_url_ofrece_ya_lo_envie_por_post():
    html = renderizar(url_enviado=URL_ENVIADO)

    assert "Ya lo envié" in html
    assert f'action="{URL_ENVIADO}"' in html
    assert 'method="post"' in html
    assert 'value="token-123"' in html


@override_config(CAV_WHATSAPP="")
def test_sin_whatsapp_cargado_solo_ofrece_el_formulario():
    html = renderizar()

    assert "Enviar por WhatsApp" not in html
    assert "Ir al formulario del CAV" in html


@override_config(CAV_FORMULARIO_URL="")
def test_sin_formulario_cargado_solo_ofrece_whatsapp():
    html = renderizar()

    assert "Enviar por WhatsApp" in html
    assert "Ir al formulario del CAV" not in html


@override_config(CAV_WHATSAPP="", CAV_FORMULARIO_URL="")
def test_sin_ningun_canal_avisa_y_no_ofrece_ya_lo_envie():
    html = renderizar(url_enviado=URL_ENVIADO)

    assert "no están disponibles" in html
    assert "Ya lo envié" not in html


def test_el_texto_se_escapa():
    html = renderizar(texto="<script>alert(1)</script>")

    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
