import io

import pytest
from django.contrib.gis.geos import Point
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from apps.fichas import servicios as fichas
from apps.imagenes.models import Fotografia
from apps.imagenes.recorte import Recorte
from apps.publicaciones import servicios as publicaciones

from .test_recorte import es_blanca, imagen_con_blanco_a_la_derecha

pytestmark = pytest.mark.django_db

# Dentro del ejido urbano (el extravío y la adopción lo guardan como domicilio).
PUNTO = Point(-68.3040, -54.8025, srid=4326)
RECORTE = Recorte(0.5, 0, 0.5)
BACKEND = "django.contrib.auth.backends.ModelBackend"


def foto():
    buffer = io.BytesIO()
    imagen_con_blanco_a_la_derecha().save(buffer, format="JPEG")
    return SimpleUploadedFile("foto.jpg", buffer.getvalue(), content_type="image/jpeg")


def miniatura_es_blanca(fotografia):
    with default_storage.open(fotografia.miniatura) as archivo:
        return es_blanca(Image.open(archivo).convert("RGB"))


@pytest.fixture
def recortes_usados(monkeypatch):
    """Anota el recorte con el que se registra cada foto (y la registra igual)."""
    usados = []
    original = publicaciones.registrar_fotografia

    def registrar(**kwargs):
        usados.append(kwargs.get("recorte"))
        return original(**kwargs)

    monkeypatch.setattr(publicaciones, "registrar_fotografia", registrar)
    monkeypatch.setattr(fichas, "registrar_fotografia", registrar)
    return usados


def test_el_extravio_usa_el_recorte(ana, vision_falsa, recortes_usados):
    publicaciones.publicar_extravio(
        ana, animal={"especie": "perro"}, archivo=foto(), punto=PUNTO, recorte=RECORTE
    )

    assert recortes_usados == [RECORTE]


def test_el_hallazgo_usa_el_recorte(ana, vision_falsa, recortes_usados):
    publicaciones.publicar_hallazgo(
        ana, animal={"especie": "perro"}, archivo=foto(), punto=PUNTO, recorte=RECORTE
    )

    assert recortes_usados == [RECORTE]


def test_el_peligroso_usa_el_recorte(ana, vision_falsa, recortes_usados):
    publicaciones.publicar_peligroso(ana, archivo=foto(), punto=PUNTO, cantidad=3, recorte=RECORTE)

    assert recortes_usados == [RECORTE]


def test_la_adopcion_usa_el_recorte_de_cada_foto(ana, vision_falsa, recortes_usados):
    publicaciones.alta_en_adopcion(
        ana,
        animal={"especie": "perro"},
        archivos=[foto(), foto()],
        recortes=[None, RECORTE],
        punto=PUNTO,
    )

    assert recortes_usados == [None, RECORTE]


def test_la_ficha_usa_el_recorte_de_cada_foto(ana, vision_falsa, recortes_usados):
    ficha = fichas.crear_ficha(ana, {"especie": "perro"})

    fichas.agregar_fotografias(ficha, ana, [foto(), foto()], [RECORTE])

    assert recortes_usados == [RECORTE, None]


def test_publicar_un_hallazgo_guarda_la_miniatura_con_el_recorte_del_formulario(
    client, ana, vision_falsa
):
    client.force_login(ana, backend=BACKEND)

    client.post(
        reverse("publicaciones:publicar_hallazgo"),
        {
            "foto": foto(),
            "latitud": PUNTO.y,
            "longitud": PUNTO.x,
            "especie": "perro",
            "recortes": "0.5,0,0.5",
        },
    )

    assert miniatura_es_blanca(Fotografia.objects.get())


def test_una_ficha_nueva_guarda_la_miniatura_con_el_recorte_del_formulario(
    client, ana, vision_falsa
):
    client.force_login(ana, backend=BACKEND)

    client.post(
        reverse("fichas:nueva"),
        {"especie": "perro", "fotos": [foto()], "recortes": "0.5,0,0.5"},
    )

    assert miniatura_es_blanca(Fotografia.objects.get())
