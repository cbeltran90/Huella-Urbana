import importlib
import io

import pytest
from django.apps import apps as registro
from django.contrib.gis.geos import Point
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw

from apps.denuncias import servicios as denuncias
from apps.imagenes import servicios
from apps.imagenes.models import Fotografia
from apps.imagenes.procesamiento import LADO_MINIATURA, miniatura_cuadrada

from .conftest import crear_imagen

pytestmark = pytest.mark.django_db


def imagen_horizontal():
    """400 × 200: negra con un cuadrado blanco en el centro (de x=100 a x=300)."""
    img = Image.new("RGB", (400, 200), "black")
    ImageDraw.Draw(img).rectangle([100, 0, 299, 199], fill="white")
    return img


def como_archivo(img):
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG")
    return SimpleUploadedFile("foto.jpg", buffer.getvalue(), content_type="image/jpeg")


def test_la_miniatura_es_cuadrada_y_recorta_al_centro():
    miniatura = miniatura_cuadrada(imagen_horizontal())

    assert miniatura.size == (LADO_MINIATURA, LADO_MINIATURA)
    # El recorte centrado se queda con el cuadrado blanco: los bordes no son negros.
    assert min(miniatura.getpixel((2, LADO_MINIATURA // 2))) > 200
    assert min(miniatura.getpixel((LADO_MINIATURA - 3, LADO_MINIATURA // 2))) > 200


def test_la_miniatura_no_cambia_la_foto_original():
    original = imagen_horizontal()

    miniatura_cuadrada(original)

    assert original.size == (400, 200)


def test_al_registrar_una_foto_se_guarda_su_miniatura(ana, vision_falsa):
    foto = servicios.registrar_fotografia(archivo=como_archivo(imagen_horizontal()), autor=ana)

    assert foto.miniatura.startswith("miniaturas/")
    with default_storage.open(foto.miniatura) as archivo:
        assert Image.open(archivo).size == (LADO_MINIATURA, LADO_MINIATURA)
    with default_storage.open(foto.archivo) as archivo:
        assert Image.open(archivo).size == (400, 200)


def test_una_foto_privada_no_tiene_miniatura(ana):
    foto = servicios.registrar_fotografia(
        archivo=crear_imagen(), autor=ana, verificar=False, privada=True
    )

    assert foto.miniatura == ""


def test_al_borrar_la_foto_se_borra_su_miniatura(ana, vision_falsa):
    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=ana)
    archivo, miniatura = foto.archivo, foto.miniatura
    assert default_storage.exists(miniatura)

    foto.delete()

    assert not default_storage.exists(miniatura)
    assert not default_storage.exists(archivo)


def migracion():
    modulo = importlib.import_module("apps.imagenes.migrations.0007_miniaturas_de_fotos_cargadas")
    return modulo.generar_miniaturas


def foto_vieja(nombre="fotos/2026/12/vieja.jpg"):
    """Una foto pública guardada antes de que existieran las miniaturas."""
    buffer = io.BytesIO()
    imagen_horizontal().save(buffer, format="JPEG")
    ruta = default_storage.save(nombre, ContentFile(buffer.getvalue()))
    return Fotografia.objects.create(archivo=ruta, hash_sha256="a" * 64)


def test_la_migracion_genera_la_miniatura_de_las_fotos_viejas():
    vieja = foto_vieja()

    migracion()(registro, None)

    vieja.refresh_from_db()
    assert vieja.miniatura.startswith("miniaturas/")
    with default_storage.open(vieja.miniatura) as archivo:
        assert Image.open(archivo).size == (LADO_MINIATURA, LADO_MINIATURA)


def test_la_migracion_se_puede_repetir_sin_cambios():
    vieja = foto_vieja()
    migracion()(registro, None)
    vieja.refresh_from_db()
    miniatura = vieja.miniatura

    migracion()(registro, None)

    vieja.refresh_from_db()
    assert vieja.miniatura == miniatura


def test_la_migracion_no_toca_las_fotos_de_denuncias(ana):
    denuncia = denuncias.crear_denuncia(
        ana,
        descripcion="Perro atado",
        punto=Point(-68.3, -54.8, srid=4326),
        archivos=[crear_imagen()],
    )

    migracion()(registro, None)

    assert denuncia.fotografias.get().miniatura == ""


def test_la_migracion_deja_sin_miniatura_una_foto_cuyo_archivo_falta():
    perdida = Fotografia.objects.create(archivo="fotos/2026/12/perdida.jpg", hash_sha256="c" * 64)

    migracion()(registro, None)

    perdida.refresh_from_db()
    assert perdida.miniatura == ""
