import pytest
from django.contrib.gis.geos import Point

from apps.cuentas.eliminacion import eliminar_cuenta
from apps.cuentas.models import EstadoCuenta, Usuario
from apps.denuncias.models import DenunciaMaltrato
from apps.imagenes.models import Fotografia

pytestmark = pytest.mark.django_db

PUNTO = Point(-68.3, -54.8, srid=4326)


def crear(email, nombre):
    return Usuario.objects.create_user(
        email, nombre, "clave-de-prueba-1", estado_cuenta=EstadoCuenta.ACTIVA
    )


def denuncia(usuario, **campos):
    return DenunciaMaltrato.objects.create(
        usuario=usuario, descripcion="Perro atado", ubicacion=PUNTO, **campos
    )


def foto(de):
    return Fotografia.objects.create(archivo="fotos/x.jpg", hash_sha256="a" * 64, denuncia=de)


@pytest.fixture(autouse=True)
def media_temporal(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def test_conserva_la_fecha_el_canal_y_el_envio_y_borra_lo_demas():
    ana = crear("ana@example.com", "Ana")
    propia = denuncia(
        ana,
        canal=DenunciaMaltrato.Canal.WHATSAPP,
        envio_declarado=True,
        codigo_seguimiento="CAV-123",
    )
    fecha = propia.fecha
    adjunta = foto(propia)

    eliminar_cuenta(ana)

    propia.refresh_from_db()
    assert propia.fecha == fecha
    assert propia.canal == DenunciaMaltrato.Canal.WHATSAPP
    assert propia.envio_declarado is True
    assert propia.usuario is None
    assert propia.descripcion == ""
    assert propia.ubicacion is None
    assert propia.codigo_seguimiento == ""
    assert not Fotografia.objects.filter(pk=adjunta.pk).exists()


def test_no_toca_las_denuncias_de_otros():
    ana = crear("ana@example.com", "Ana")
    beto = crear("beto@example.com", "Beto")
    ajena = denuncia(beto)
    adjunta = foto(ajena)

    eliminar_cuenta(ana)

    ajena.refresh_from_db()
    assert ajena.usuario == beto
    assert ajena.descripcion == "Perro atado"
    assert Fotografia.objects.filter(pk=adjunta.pk).exists()
