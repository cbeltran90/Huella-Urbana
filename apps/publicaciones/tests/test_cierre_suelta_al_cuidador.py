import pytest
from django.urls import reverse
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Rol
from apps.fichas.models import FichaAnimal
from apps.fichas.permisos import puede_editar
from apps.publicaciones import resolucion
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

Tipo = Publicacion.Tipo

pytestmark = pytest.mark.django_db


@pytest.fixture
def moderadora(django_user_model):
    return django_user_model.objects.create_user(
        "mora@ejemplo.com",
        "Mora",
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=Rol.MODERADOR,
    )


@pytest.fixture
def ficha_con_quien_la_encontro(ana, beto):
    """La ficha del dueño después de confirmar una coincidencia: heredó a quien la tenía."""
    ficha = baker.make(FichaAnimal, especie="perro", responsable=ana, cuidador=beto)
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)
    return ficha


def test_al_cerrar_el_caso_quien_la_encontro_deja_de_estar_a_cargo(
    ana, beto, ficha_con_quien_la_encontro
):
    ficha = ficha_con_quien_la_encontro
    assert puede_editar(beto, ficha)

    resolucion.resolver_caso(ficha, ana)

    ficha.refresh_from_db()
    assert ficha.cuidador_id is None
    assert ficha.responsable == ana
    assert not puede_editar(beto, ficha)


def test_tambien_se_borra_el_contacto_de_quien_no_tiene_cuenta(ana):
    ficha = baker.make(
        FichaAnimal,
        especie="perro",
        responsable=ana,
        cuidador=None,
        cuidador_contacto="2901-555555",
    )
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)

    resolucion.resolver_caso(ficha, ana)

    ficha.refresh_from_db()
    assert ficha.cuidador_contacto == ""


def test_cerrar_el_caso_desde_la_pantalla_hace_lo_mismo(
    entrar, ana, beto, ficha_con_quien_la_encontro
):
    ficha = ficha_con_quien_la_encontro

    respuesta = entrar(ana).post(reverse("publicaciones:resolver_caso", args=[ficha.pk]))

    assert respuesta.status_code == 302
    ficha.refresh_from_db()
    assert ficha.cuidador_id is None


def test_sin_responsable_el_cuidador_sigue_siendo_quien_la_tiene(beto, moderadora):
    ficha = baker.make(
        FichaAnimal,
        especie="perro",
        responsable=None,
        cuidador=beto,
        estado=FichaAnimal.Estado.SIN_RESPONSABLE,
    )
    hacer_publicacion(beto, tipo=Tipo.HALLAZGO, ficha=ficha)

    resolucion.resolver_caso(ficha, moderadora)

    ficha.refresh_from_db()
    assert ficha.cuidador == beto


def test_en_transito_el_hogar_sigue_siendo_el_cuidador(ana, beto):
    ficha = baker.make(
        FichaAnimal,
        especie="perro",
        responsable=ana,
        cuidador=beto,
        estado=FichaAnimal.Estado.EN_TRANSITO,
    )
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)

    resolucion.resolver_caso(ficha, ana)

    ficha.refresh_from_db()
    assert ficha.cuidador == beto


def test_confirmar_al_dueno_sigue_quitando_al_cuidador(ana, beto, moderadora):
    ficha = baker.make(
        FichaAnimal,
        especie="perro",
        responsable=None,
        cuidador=beto,
        estado=FichaAnimal.Estado.SIN_RESPONSABLE,
    )
    extravio = hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)

    resolucion.confirmar_dueno(ficha, extravio, moderadora)

    ficha.refresh_from_db()
    assert ficha.responsable == ana
    assert ficha.cuidador_id is None
