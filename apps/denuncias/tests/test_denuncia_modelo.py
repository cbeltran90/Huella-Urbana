import pytest
from django.contrib.gis.geos import Point

from apps.cuentas.models import EstadoCuenta, Usuario
from apps.denuncias.models import DenunciaMaltrato
from apps.imagenes.models import Fotografia

pytestmark = pytest.mark.django_db

PUNTO = Point(-68.30, -54.80, srid=4326)


@pytest.fixture
def ana():
    return Usuario.objects.create_user(
        "ana@example.com", "Ana", "clave-de-prueba-1", estado_cuenta=EstadoCuenta.ACTIVA
    )


def denuncia(usuario):
    return DenunciaMaltrato.objects.create(
        usuario=usuario, descripcion="Perro atado sin agua", ubicacion=PUNTO
    )


def test_nace_sin_canal_ni_envio(ana):
    nueva = denuncia(ana)

    assert nueva.canal == ""
    assert nueva.envio_declarado is False
    assert nueva.codigo_seguimiento == ""
    assert nueva.fecha is not None
    assert str(nueva) == f"Denuncia #{nueva.pk}"


def test_tiene_sus_fotos(ana):
    nueva = denuncia(ana)
    foto = Fotografia.objects.create(archivo="fotos/x.jpg", hash_sha256="a" * 64, denuncia=nueva)

    assert list(nueva.fotografias.all()) == [foto]


def test_al_borrar_la_denuncia_se_borran_sus_fotos(ana):
    nueva = denuncia(ana)
    foto = Fotografia.objects.create(archivo="fotos/x.jpg", hash_sha256="a" * 64, denuncia=nueva)

    nueva.delete()

    assert not Fotografia.objects.filter(pk=foto.pk).exists()


def test_si_se_borra_la_cuenta_la_denuncia_queda(ana):
    nueva = denuncia(ana)

    ana.delete()

    nueva.refresh_from_db()
    assert nueva.usuario is None
