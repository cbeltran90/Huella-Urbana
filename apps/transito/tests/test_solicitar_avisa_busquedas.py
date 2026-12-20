import pytest
from django.contrib.gis.geos import Point

from apps.cuentas.models import EstadoCuenta, Usuario
from apps.cuentas.servicios import guardar_domicilio
from apps.fichas.models import FichaAnimal
from apps.transito import relevo, solicitud
from apps.transito.solicitud import UbicacionInvalida

PUNTO = Point(-68.3040, -54.8025, srid=4326)  # dentro de Ushuaia

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com",
        nombre.title(),
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
    )


def crear_ficha(cuidador):
    return FichaAnimal.objects.create(
        nombre="Bruno",
        especie="perro",
        estado=FichaAnimal.Estado.SIN_RESPONSABLE,
        cuidador=cuidador,
    )


@pytest.fixture
def avisadas(monkeypatch):
    fichas = []
    monkeypatch.setattr(relevo, "avisar_busquedas", fichas.append)
    return fichas


def test_al_pasar_a_en_adopcion_avisa_a_las_busquedas(avisadas, django_capture_on_commit_callbacks):
    cuidador = crear_usuario("carla")
    guardar_domicilio(cuidador, PUNTO)
    ficha = crear_ficha(cuidador)

    with django_capture_on_commit_callbacks(execute=True):
        solicitud.solicitar_transito(ficha, cuidador)

    assert [f.pk for f in avisadas] == [ficha.pk]


def test_si_la_solicitud_falla_no_avisa(avisadas, django_capture_on_commit_callbacks):
    sin_domicilio = crear_usuario("sin")
    ficha = crear_ficha(sin_domicilio)

    with django_capture_on_commit_callbacks(execute=True):
        with pytest.raises(UbicacionInvalida):
            solicitud.solicitar_transito(ficha, sin_domicilio)

    assert avisadas == []
