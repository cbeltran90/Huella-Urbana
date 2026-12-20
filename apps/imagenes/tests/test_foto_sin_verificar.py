import numpy as np
import pytest
from django.contrib.gis.geos import Point

from apps.denuncias.models import DenunciaMaltrato
from apps.imagenes import servicios, vision
from apps.imagenes.models import Fotografia

from .conftest import crear_imagen

pytestmark = pytest.mark.django_db


def foto_de_denuncia(autor):
    denuncia = DenunciaMaltrato.objects.create(
        usuario=autor, descripcion="Perro atado", ubicacion=Point(-68.3, -54.8, srid=4326)
    )
    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=autor, verificar=False)
    foto.denuncia = denuncia
    foto.save(update_fields=["denuncia"])
    return foto


def test_sin_verificar_no_analiza_ni_marca(ana, monkeypatch):
    def no_deberia_llamarse(img):
        raise AssertionError("no tenía que verificar la foto")

    monkeypatch.setattr(vision, "analizar", no_deberia_llamarse)

    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=ana, verificar=False)

    assert foto.motivo_revision == ""
    assert foto.tiene_animal is None
    assert foto.embedding is None
    assert foto.hash_sha256 and foto.hash_perceptual
    assert foto.subida_por == ana


def test_sin_verificar_no_se_marca_aunque_este_repetida(ana, beto, vision_falsa):
    servicios.registrar_fotografia(archivo=crear_imagen(), autor=ana)

    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=beto, verificar=False)

    assert foto.motivo_revision == ""


def test_una_foto_publica_igual_a_la_de_una_denuncia_no_se_marca(ana, beto, vision_falsa):
    foto_de_denuncia(ana)

    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=beto)

    assert foto.motivo_revision == ""


def test_verificando_sigue_marcando_las_que_no_tienen_animal(ana, vision_falsa):
    vision_falsa["valor"] = (np.ones(4, dtype=np.float32) / 2, False)

    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=ana)

    assert foto.motivo_revision == Fotografia.MotivoRevision.SIN_ANIMAL
