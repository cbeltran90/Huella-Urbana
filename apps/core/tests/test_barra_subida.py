from django.contrib.staticfiles import finders
from django.template.loader import render_to_string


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
