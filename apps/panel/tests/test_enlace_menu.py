import pytest
from django.contrib.auth.models import AnonymousUser
from django.template.loader import render_to_string
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario

pytestmark = pytest.mark.django_db


def menu(rf, usuario):
    request = rf.get("/")
    request.user = usuario
    return render_to_string("componentes/_nav.html", request=request)


def cuenta(rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        "ana@example.com", "Ana", "clave-de-prueba-1", estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


@pytest.mark.parametrize("rol", [Rol.MODERADOR, Rol.ADMINISTRADOR])
def test_moderadores_y_administradores_ven_el_panel(rf, rol):
    html = menu(rf, cuenta(rol))

    assert reverse("panel:inicio") in html
    assert "Panel de moderación" in html


def test_un_registrado_no_ve_el_panel(rf):
    assert reverse("panel:inicio") not in menu(rf, cuenta())


def test_sin_sesion_no_ve_el_panel(rf):
    assert reverse("panel:inicio") not in menu(rf, AnonymousUser())


def test_las_secciones_ya_no_estan_sueltas_en_el_menu_de_la_cuenta(rf):
    html = menu(rf, cuenta(Rol.MODERADOR))

    assert reverse("panel:usuarios") not in html
    assert reverse("panel:imagenes") not in html
    assert reverse("panel:reportes") not in html
    assert reverse("panel:fusiones") not in html
    assert reverse("panel:silvestres") not in html


def test_el_admin_de_django_se_llama_administracion(rf):
    html = menu(rf, cuenta(Rol.ADMINISTRADOR))

    assert reverse("admin:index") in html
    assert "Administración" in html
