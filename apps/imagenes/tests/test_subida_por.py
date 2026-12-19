import pytest
from model_bakery import baker

from apps.fichas.models import FichaAnimal
from apps.imagenes import servicios
from apps.imagenes.models import Fotografia

from .conftest import crear_imagen

pytestmark = pytest.mark.django_db


def test_guarda_quien_subio_la_foto(ana, vision_falsa):
    ficha = baker.make(FichaAnimal, responsable=ana)

    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=ana, ficha=ficha)

    assert foto.subida_por == ana


def test_sin_autor_queda_vacio(vision_falsa):
    foto = servicios.registrar_fotografia(archivo=crear_imagen())

    assert foto.subida_por is None


def test_si_se_borra_la_cuenta_la_foto_queda(ana, vision_falsa):
    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=ana)

    ana.delete()

    foto.refresh_from_db()
    assert foto.subida_por is None
    assert Fotografia.objects.filter(pk=foto.pk).exists()
