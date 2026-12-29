import re
from pathlib import Path

import pytest
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta
from apps.imagenes.procesamiento import MAX_LADO

BACKEND = "django.contrib.auth.backends.ModelBackend"


@pytest.fixture
def ana(django_user_model):
    return django_user_model.objects.create_user(
        "ana@ejemplo.com", "Ana", "clave-de-prueba-1", estado_cuenta=EstadoCuenta.ACTIVA
    )


def pagina(client, usuario, nombre):
    client.force_login(usuario, backend=BACKEND)
    return client.get(reverse(nombre)).content.decode()


def test_el_script_de_la_barra_existe():
    assert finders.find("js/subida.js") is not None


def test_el_fragmento_carga_el_script():
    assert "js/subida.js" in render_to_string("componentes/_subida_js.html")


def test_la_barra_empieza_oculta_y_es_accesible():
    html = render_to_string("componentes/_barra_subida.html")

    assert "data-barra-subida hidden" in html
    assert 'role="progressbar"' in html
    assert 'aria-valuemin="0"' in html
    assert 'aria-valuemax="100"' in html
    assert 'aria-live="polite"' in html
    assert "bg-primario" in html  # el verde del sitio


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("nombre", "texto"),
    [
        ("publicaciones:publicar_extravio", "Publicando…"),
        ("publicaciones:publicar_hallazgo", "Publicando…"),
        ("publicaciones:publicar_peligroso", "Publicando…"),
        ("publicaciones:alta_adopcion", "Publicando…"),
        ("publicaciones:publicar_silvestre", "Guardando…"),
    ],
)
def test_publicar_tiene_la_barra_de_progreso(client, ana, nombre, texto):
    html = pagina(client, ana, nombre)

    assert f'data-subida="{texto}"' in html
    assert "data-barra-subida" in html
    assert "js/subida.js" in html


@pytest.mark.django_db
@pytest.mark.parametrize("nombre", ["fichas:nueva", "denuncias:denunciar"])
def test_fichas_y_denuncias_tienen_la_barra_de_progreso(client, ana, nombre):
    html = pagina(client, ana, nombre)

    assert 'data-subida="Guardando…"' in html
    assert "data-barra-subida" in html
    assert "js/subida.js" in html


def test_el_script_achica_las_fotos_al_mismo_tamano_que_el_servidor():
    # Si cambia MAX_LADO en apps/imagenes/procesamiento.py, hay que cambiarlo en subida.js.
    with open(finders.find("js/subida.js"), encoding="utf-8") as archivo:
        script = archivo.read()

    assert f"const MAX_LADO = {MAX_LADO};" in script
    assert "Preparando las fotos…" in script


def test_el_script_avisa_cuando_el_servidor_rechaza_el_envio():
    with open(finders.find("js/subida.js"), encoding="utf-8") as archivo:
        script = archivo.read()

    assert "pedido.status === 413" in script
    assert "Las fotos pesan demasiado para subirlas juntas." in script
    assert "pedido.status >= 400" in script


def test_el_limite_de_las_fotos_coincide_con_el_de_caddy():
    # Si cambia max_size en los Caddyfile, hay que cambiar LIMITE_DEL_SERVIDOR en pasos.js.
    raiz = Path(finders.find("js/pasos.js")).parents[2]
    for nombre in ("Caddyfile", "Caddyfile.dev"):
        texto = (raiz / nombre).read_text(encoding="utf-8")
        assert re.search(r"max_size\s+20MB", texto), nombre
    with open(finders.find("js/pasos.js"), encoding="utf-8") as archivo:
        script = archivo.read()

    assert "const LIMITE_DEL_SERVIDOR = 20 * 1024 * 1024;" in script
    assert "Las fotos pesan demasiado para subirlas juntas." in script
