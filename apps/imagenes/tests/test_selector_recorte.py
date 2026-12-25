from django.contrib.staticfiles import finders
from django.template.loader import render_to_string


def test_el_script_del_selector_existe():
    assert finders.find("js/recorte.js") is not None


def test_el_fragmento_carga_el_script_del_selector():
    html = render_to_string("imagenes/_selector_recorte_js.html")

    assert "js/recorte.js" in html
