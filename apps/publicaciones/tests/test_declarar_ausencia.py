from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.utils import timezone
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Rol
from apps.fichas import ausencia
from apps.fichas.models import FichaAnimal
from apps.notificaciones.models import Notificacion
from apps.publicaciones.models import Publicacion
from apps.transito import solicitud

from .conftest import DOMICILIO, hacer_publicacion

pytestmark = pytest.mark.django_db

Estado = FichaAnimal.Estado


@pytest.fixture
def moderador(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com",
        "Mod",
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=Rol.MODERADOR,
    )


@pytest.fixture
def sin_responsable(ana):
    """Ana tiene a su cargo un animal hallado hace 30 días, con su hallazgo vigente."""
    return baker.make(
        FichaAnimal,
        especie="perro",
        nombre="Rex",
        estado=Estado.SIN_RESPONSABLE,
        cuidador=ana,
        sin_responsable_desde=timezone.localdate() - timedelta(days=30),
    )


def adopciones_vigentes(ficha):
    return ficha.publicaciones.filter(
        tipo=Publicacion.Tipo.ADOPCION, estado=Publicacion.Estado.VIGENTE
    )


# ---------------------------------------------------------------- el sistema (CU-52)
def test_el_sistema_pasa_a_adopcion_y_publica(sin_responsable, ana, con_domicilio):
    hallazgo = hacer_publicacion(ana, tipo=Publicacion.Tipo.HALLAZGO, ficha=sin_responsable)

    ausencia.declarar_ausencia(sin_responsable)

    sin_responsable.refresh_from_db()
    hallazgo.refresh_from_db()
    publicacion = adopciones_vigentes(sin_responsable).get()
    assert sin_responsable.estado == Estado.EN_ADOPCION
    assert not sin_responsable.es_privada
    assert sin_responsable.cuidador == ana
    assert publicacion.autor == ana
    assert hallazgo.estado == Publicacion.Estado.RESUELTA


def test_el_sistema_le_avisa_a_quien_la_tiene(sin_responsable, ana, con_domicilio):
    ausencia.declarar_ausencia(sin_responsable)

    assert Notificacion.objects.filter(
        usuario=ana, tipo=Notificacion.Tipo.VENCIMIENTO_PLAZO, ficha=sin_responsable
    ).exists()


def test_correrlo_dos_veces_no_duplica(sin_responsable, con_domicilio):
    ausencia.declarar_ausencia(sin_responsable)

    with pytest.raises(ausencia.AusenciaNoAplicable, match="ya no está sin responsable"):
        ausencia.declarar_ausencia(sin_responsable)

    assert adopciones_vigentes(sin_responsable).count() == 1
    assert Notificacion.objects.filter(ficha=sin_responsable).count() == 1


def test_sin_nadie_a_cargo_no_pasa_sola(con_domicilio):
    ficha = baker.make(FichaAnimal, especie="perro", estado=Estado.SIN_RESPONSABLE, cuidador=None)

    with pytest.raises(ausencia.AusenciaNoAplicable, match="Nadie"):
        ausencia.declarar_ausencia(ficha)

    ficha.refresh_from_db()
    assert ficha.estado == Estado.SIN_RESPONSABLE


def test_si_quien_la_tiene_no_tiene_domicilio_no_pasa_sola(sin_responsable):
    with pytest.raises(ausencia.AusenciaNoAplicable, match="domicilio"):
        ausencia.declarar_ausencia(sin_responsable)

    sin_responsable.refresh_from_db()
    assert sin_responsable.estado == Estado.SIN_RESPONSABLE
    assert not adopciones_vigentes(sin_responsable).exists()


@pytest.mark.parametrize("estado", [Estado.REGISTRADO, Estado.EN_ADOPCION, Estado.EN_TRANSITO])
def test_solo_las_fichas_sin_responsable(estado, ana, con_domicilio):
    ficha = baker.make(FichaAnimal, especie="perro", estado=estado, cuidador=ana)

    with pytest.raises(ausencia.AusenciaNoAplicable):
        ausencia.declarar_ausencia(ficha)


# ---------------------------------------------------------------- una persona
def test_quien_la_tiene_a_cargo_la_declara(sin_responsable, ana, con_domicilio):
    ausencia.declarar_ausencia(sin_responsable, ana)

    sin_responsable.refresh_from_db()
    assert sin_responsable.estado == Estado.EN_ADOPCION
    assert adopciones_vigentes(sin_responsable).count() == 1


def test_otra_persona_no_puede(sin_responsable, beto, con_domicilio):
    with pytest.raises(solicitud.SolicitudNoPermitida):
        ausencia.declarar_ausencia(sin_responsable, beto)

    sin_responsable.refresh_from_db()
    assert sin_responsable.estado == Estado.SIN_RESPONSABLE


def test_un_moderador_la_declara_marcando_el_punto(moderador):
    ficha = baker.make(FichaAnimal, especie="perro", estado=Estado.SIN_RESPONSABLE, cuidador=None)

    ausencia.declarar_ausencia(ficha, moderador, punto=Point(DOMICILIO.x, DOMICILIO.y, srid=4326))

    ficha.refresh_from_db()
    assert ficha.estado == Estado.EN_ADOPCION
    assert adopciones_vigentes(ficha).count() == 1
