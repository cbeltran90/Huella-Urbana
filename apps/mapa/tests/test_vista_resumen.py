import pytest
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker

from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

Tipo, Estado = Publicacion.Tipo, Publicacion.Estado

pytestmark = pytest.mark.django_db


def _resumen(client, publicacion):
    url = reverse("mapa:resumen", args=[publicacion.pk])
    return client.get(url, HTTP_HX_REQUEST="true")


def test_un_visitante_ve_el_resumen_con_enlace_a_la_publicacion(client, ana):
    publicacion = hacer_publicacion(ana, tipo=Tipo.HALLAZGO, especie="perro")

    respuesta = _resumen(client, publicacion)

    assert respuesta.status_code == 200
    html = respuesta.content.decode()
    assert "Hallazgo" in html
    assert reverse("publicaciones:detalle", args=[publicacion.pk]) in html


def test_muestra_la_ficha_solo_si_es_publica(client, ana):
    publica = baker.make(FichaAnimal, especie="perro", nombre="Firulais", es_privada=False)
    privada = baker.make(FichaAnimal, especie="gato", nombre="Secreta", es_privada=True)

    con_publica = _resumen(client, hacer_publicacion(ana, ficha=publica)).content.decode()
    con_privada = _resumen(client, hacer_publicacion(ana, ficha=privada)).content.decode()

    assert "Firulais" in con_publica
    assert reverse("fichas:detalle", args=[publica.pk]) in con_publica
    assert "Secreta" not in con_privada
    assert reverse("fichas:detalle", args=[privada.pk]) not in con_privada


@pytest.mark.parametrize(
    "campos",
    [{"estado": Estado.RESUELTA}, {"estado": Estado.ELIMINADA}, {"tipo": Tipo.SILVESTRE}],
)
def test_lo_que_no_esta_en_el_mapa_no_tiene_resumen(client, ana, campos):
    assert _resumen(client, hacer_publicacion(ana, **campos)).status_code == 404


def test_sin_htmx_lleva_al_detalle_completo(client, ana):
    publicacion = hacer_publicacion(ana)

    respuesta = client.get(reverse("mapa:resumen", args=[publicacion.pk]))

    assert respuesta.status_code == 302
    assert respuesta.url == reverse("publicaciones:detalle", args=[publicacion.pk])


def test_muestra_el_telefono_para_escribir_por_whatsapp(client, ana):
    publicacion = hacer_publicacion(ana, tipo=Tipo.ADOPCION, telefono_visible="2901 444444")

    html = _resumen(client, publicacion).content.decode()

    assert "Para consultar, escribile al" in html
    assert 'href="https://wa.me/5492901444444"' in html


def test_no_muestra_las_fotos_marcadas_para_revision(client, ana):
    ficha = baker.make(FichaAnimal, especie="perro", es_privada=False)
    baker.make(
        Fotografia,
        ficha=ficha,
        archivo="fichas/marcada.jpg",
        motivo_revision=Fotografia.MotivoRevision.SIN_ANIMAL,
    )
    baker.make(Fotografia, ficha=ficha, archivo="fichas/buena.jpg")

    html = _resumen(client, hacer_publicacion(ana, ficha=ficha)).content.decode()

    assert "fichas/buena.jpg" in html
    assert "fichas/marcada.jpg" not in html


def test_un_peligroso_sin_ficha_muestra_su_propia_foto(client, ana):
    publicacion = hacer_publicacion(ana, tipo=Tipo.PELIGROSO, cantidad_estimada=4)
    baker.make(Fotografia, publicacion=publicacion, archivo="fotos/jauria.jpg")

    html = _resumen(client, publicacion).content.decode()

    assert "fotos/jauria.jpg" in html


def test_un_peligroso_sin_ficha_no_muestra_su_foto_marcada(client, ana):
    publicacion = hacer_publicacion(ana, tipo=Tipo.PELIGROSO, cantidad_estimada=4)
    baker.make(
        Fotografia,
        publicacion=publicacion,
        archivo="fotos/repetida.jpg",
        motivo_revision=Fotografia.MotivoRevision.DUPLICADA,
    )

    html = _resumen(client, publicacion).content.decode()

    assert "fotos/repetida.jpg" not in html


def test_sin_foto_muestra_el_cuadro_sin_foto(client, ana):
    html = _resumen(client, hacer_publicacion(ana)).content.decode()

    assert "Sin foto" in html


def test_el_detalle_empieza_cerrado_y_tiene_los_datos(client, ana):
    publicacion = hacer_publicacion(ana, tipo=Tipo.ADOPCION, especie="perro", color="Negra")

    html = _resumen(client, publicacion).content.decode()

    assert 'aria-controls="mapa-resumen-detalle"' in html
    assert 'aria-expanded="false"' in html
    assert 'id="mapa-resumen-detalle"' in html
    assert "Negra" in html
    assert f"Publicada el {timezone.localtime(publicacion.fecha):%d/%m/%Y}" in html


def test_muestra_la_etiqueta_urgente(client, ana):
    publicacion = hacer_publicacion(ana, tipo=Tipo.ADOPCION, etiqueta_urgente=True)

    html = _resumen(client, publicacion).content.decode()

    assert "Urgente" in html


def test_sin_ficha_publica_no_ofrece_ver_la_ficha(client, ana):
    publicacion = hacer_publicacion(ana, tipo=Tipo.PELIGROSO, cantidad_estimada=3)

    html = _resumen(client, publicacion).content.decode()

    assert "Ver la publicación" in html
    assert "Ver la ficha y su historia" not in html


def test_usa_la_miniatura_de_la_foto(client, ana):
    ficha = baker.make(FichaAnimal, especie="perro", es_privada=False)
    baker.make(
        Fotografia,
        ficha=ficha,
        archivo="fotos/completa.jpg",
        miniatura="miniaturas/chica.jpg",
    )

    html = _resumen(client, hacer_publicacion(ana, ficha=ficha)).content.decode()

    assert "miniaturas/chica.jpg" in html
    assert "fotos/completa.jpg" not in html


def test_sin_miniatura_usa_la_foto_completa(client, ana):
    ficha = baker.make(FichaAnimal, especie="perro", es_privada=False)
    baker.make(Fotografia, ficha=ficha, archivo="fotos/completa.jpg", miniatura="")

    html = _resumen(client, hacer_publicacion(ana, ficha=ficha)).content.decode()

    assert "fotos/completa.jpg" in html
