import pytest
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.urls import reverse

from apps.fichas import servicios as fichas

BACKEND = "django.contrib.auth.backends.ModelBackend"


def test_el_script_del_selector_existe():
    assert finders.find("js/recorte.js") is not None


def test_el_fragmento_carga_el_script_del_selector():
    html = render_to_string("imagenes/_selector_recorte_js.html")

    assert "js/recorte.js" in html


def pagina(client, usuario, nombre):
    client.force_login(usuario, backend=BACKEND)
    return client.get(reverse(nombre)).content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "nombre",
    [
        "publicaciones:publicar_extravio",
        "publicaciones:publicar_hallazgo",
        "publicaciones:publicar_peligroso",
    ],
)
def test_publicar_con_una_foto_tiene_el_selector_de_recorte(client, ana, nombre):
    html = pagina(client, ana, nombre)

    assert 'data-recorte="id_recortes"' in html
    assert 'type="hidden" name="recortes"' in html
    assert "js/recorte.js" in html


@pytest.mark.django_db
def test_fauna_silvestre_no_tiene_el_selector_de_recorte(client, ana):
    html = pagina(client, ana, "publicaciones:publicar_silvestre")

    assert "data-recorte" not in html
    assert "js/recorte.js" not in html


@pytest.mark.django_db
@pytest.mark.parametrize(
    "nombre", ["publicaciones:publicar_extravio", "publicaciones:publicar_hallazgo"]
)
def test_la_palabra_foto_no_se_repite_en_pantalla(client, ana, nombre):
    html = pagina(client, ana, nombre)

    assert 'class="sr-only">Foto</label>' in html


@pytest.mark.django_db
@pytest.mark.parametrize("nombre", ["publicaciones:alta_adopcion", "fichas:nueva"])
def test_publicar_con_varias_fotos_tiene_el_selector_de_recorte(client, ana, nombre):
    html = pagina(client, ana, nombre)

    assert 'data-recorte="id_recortes"' in html
    assert 'type="hidden" name="recortes"' in html
    assert "js/recorte.js" in html


@pytest.mark.django_db
def test_editar_la_ficha_tiene_el_selector_de_recorte(client, ana):
    ficha = fichas.crear_ficha(ana, {"especie": "perro"})
    client.force_login(ana, backend=BACKEND)

    html = client.get(reverse("fichas:editar", args=[ficha.pk])).content.decode()

    assert 'data-recorte="id_recortes"' in html
    assert "js/recorte.js" in html


@pytest.mark.django_db
def test_en_adopcion_la_palabra_fotos_no_se_repite_en_pantalla(client, ana):
    html = pagina(client, ana, "publicaciones:alta_adopcion")

    assert 'class="sr-only">Fotos</label>' in html


@pytest.mark.django_db
def test_la_ficha_tiene_el_boton_seleccionar_archivo(client, ana):
    html = pagina(client, ana, "fichas:nueva")

    assert "Seleccionar archivo" in html
    assert 'data-recorte-en="selector-recorte-fotos"' in html
    assert 'id="selector-recorte-fotos"' in html


@pytest.mark.django_db
@pytest.mark.parametrize(
    "nombre",
    [
        "publicaciones:publicar_extravio",
        "publicaciones:publicar_hallazgo",
        "publicaciones:publicar_peligroso",
        "publicaciones:alta_adopcion",
    ],
)
def test_todos_los_formularios_tienen_el_boton_seleccionar_archivo(client, ana, nombre):
    html = pagina(client, ana, nombre)

    assert "Seleccionar archivo" in html
    assert "hasta 10 MB" in html
    assert 'class="peer sr-only"' in html
