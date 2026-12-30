import pytest
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.panel import menu

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"


def activas(ruta):
    return [entrada["titulo"] for entrada in menu.entradas(ruta) if entrada["activa"]]


def test_todas_las_secciones_tienen_direccion():
    direcciones = [entrada["url"] for entrada in menu.entradas("/")]

    assert len(direcciones) == len(menu.SECCIONES)
    assert all(direccion.startswith("/") for direccion in direcciones)


def test_en_el_inicio_solo_el_inicio_esta_activo():
    assert activas(reverse("panel:inicio")) == ["Inicio"]


def test_una_pagina_interna_marca_su_seccion():
    assert activas(reverse("panel:reporte", args=[5])) == ["Reportes"]


def test_fuera_del_panel_no_hay_ninguna_activa():
    assert activas("/mapa/") == []


def test_incluye_el_directorio_las_novedades_y_las_estadisticas():
    direcciones = [entrada["url"] for entrada in menu.entradas("/")]

    assert reverse("contenidos:contactos") in direcciones
    assert reverse("contenidos:novedades") in direcciones
    assert reverse("estadisticas:inicio") in direcciones


@pytest.mark.django_db
def test_el_inicio_muestra_el_menu_con_todas_las_secciones(client):
    moderador = Usuario.objects.create_user(
        "mod@example.com",
        "Mod",
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=Rol.MODERADOR,
    )
    client.force_login(moderador, backend=BACKEND_MODELO)

    contenido = client.get(reverse("panel:inicio")).content.decode()

    for titulo, nombre_url in menu.SECCIONES:
        assert titulo in contenido
        assert f'href="{reverse(nombre_url)}"' in contenido
    assert contenido.count('aria-current="page"') == 2  # el menú del celular y el de la compu
