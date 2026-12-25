import io

import pytest
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw

from apps.imagenes import servicios
from apps.imagenes.procesamiento import LADO_MINIATURA, miniatura_cuadrada
from apps.imagenes.recorte import Recorte, caja, leer


def imagen_con_blanco_a_la_derecha():
    """400 × 200: la mitad izquierda negra y la derecha blanca (de x=200 a x=399)."""
    img = Image.new("RGB", (400, 200), "black")
    ImageDraw.Draw(img).rectangle([200, 0, 399, 199], fill="white")
    return img


def es_blanca(img):
    return min(min(img.getpixel(punto)) for punto in [(2, 2), (LADO_MINIATURA - 3, 2)]) > 200


def test_lee_un_recorte_valido():
    assert leer("0.5,0,0.5") == Recorte(0.5, 0.0, 0.5)


@pytest.mark.parametrize(
    "texto",
    ["", None, "a,b,c", "0.1,0.2", "0.1,0.2,0.3,0.4", "0.5,0.5,0", "-0.1,0,0.5", "nan,0,0.5"],
)
def test_lo_que_no_es_un_recorte_valido_da_none(texto):
    assert leer(texto) is None


def test_la_caja_es_cuadrada_y_queda_dentro_de_la_foto():
    # Un lado más grande que el alto se achica, y un borde que se sale se corre hacia adentro.
    izquierda, arriba, derecha, abajo = caja(Recorte(0.9, 0.9, 1), 400, 200)

    assert derecha - izquierda == abajo - arriba == 200
    assert (izquierda, arriba) == (200, 0)


def test_la_miniatura_usa_el_recorte_elegido():
    miniatura = miniatura_cuadrada(imagen_con_blanco_a_la_derecha(), Recorte(0.5, 0, 0.5))

    assert miniatura.size == (LADO_MINIATURA, LADO_MINIATURA)
    assert es_blanca(miniatura)


def test_sin_recorte_sigue_recortando_al_centro():
    miniatura = miniatura_cuadrada(imagen_con_blanco_a_la_derecha())

    # El centro de 400 × 200 toma la mitad negra y la blanca: el borde izquierdo es negro.
    assert max(miniatura.getpixel((2, LADO_MINIATURA // 2))) < 50


@pytest.mark.django_db
def test_al_registrar_la_foto_la_miniatura_usa_el_recorte(ana, vision_falsa):
    buffer = io.BytesIO()
    imagen_con_blanco_a_la_derecha().save(buffer, format="JPEG")
    archivo = SimpleUploadedFile("foto.jpg", buffer.getvalue(), content_type="image/jpeg")

    foto = servicios.registrar_fotografia(archivo=archivo, autor=ana, recorte=Recorte(0.5, 0, 0.5))

    with default_storage.open(foto.miniatura) as guardada:
        assert es_blanca(Image.open(guardada).convert("RGB"))
