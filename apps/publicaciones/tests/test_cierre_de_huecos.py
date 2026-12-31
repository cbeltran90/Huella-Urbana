"""Huecos que dejó la auditoría de los casos de uso de B (H1, H2 y H7)."""

from unittest import mock

import pytest
from django.urls import reverse
from model_bakery import baker

from apps.fichas import ausencia, oferta
from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.publicaciones import servicios
from apps.publicaciones.models import Publicacion
from apps.transito import relevo

from .conftest import crear_imagen, hacer_publicacion

pytestmark = pytest.mark.django_db

Estado = FichaAnimal.Estado
ANIMAL = {"especie": "perro", "tamano": "mediano", "nombre": "Rex", "color": "negro"}


# --- H1: CU-12 2A, no hay fichas candidatas ---


def test_sin_candidatas_la_pantalla_lo_dice(entrar, ana):
    publicacion = hacer_publicacion(ana, tipo=Publicacion.Tipo.EXTRAVIO)

    respuesta = entrar(ana).get(reverse("publicaciones:candidatas", args=[publicacion.pk]))

    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert "No encontramos fichas candidatas" in contenido
    assert "Encontramos fichas parecidas" not in contenido
    assert "Volver a la publicación" in contenido


def test_sin_candidatas_el_boton_lleva_al_detalle(entrar, ana):
    publicacion = hacer_publicacion(ana, tipo=Publicacion.Tipo.EXTRAVIO)

    respuesta = entrar(ana).post(reverse("publicaciones:candidatas", args=[publicacion.pk]))

    assert respuesta.status_code == 302
    assert respuesta.url == reverse("publicaciones:detalle", args=[publicacion.pk])


# --- H2: CU-40 5A, texto ofensivo en un avistamiento de fauna silvestre ---


def test_el_silvestre_con_texto_ofensivo_se_rechaza(entrar, ana):
    datos = {
        "foto": crear_imagen(),
        "latitud": -54.8,
        "longitud": -68.3,
        "cantidad_estimada": 2,
        "descripcion": "mierda",
    }

    respuesta = entrar(ana).post(reverse("publicaciones:publicar_silvestre"), datos)

    assert respuesta.status_code == 200
    assert "Texto ofensivo" in respuesta.content.decode()
    assert not Publicacion.objects.exists()


# --- H7: CU-11, 16 y 55, aviso a quienes buscan un animal así (CU-32) ---


def test_el_alta_en_adopcion_avisa_a_las_busquedas(
    ana, con_domicilio, django_capture_on_commit_callbacks
):
    with mock.patch.object(relevo, "avisar_busquedas") as avisar:
        with django_capture_on_commit_callbacks(execute=True):
            publicacion = servicios.alta_en_adopcion(ana, animal=ANIMAL, archivos=[crear_imagen()])

    avisar.assert_called_once()
    assert avisar.call_args.args[0].pk == publicacion.ficha.pk


def test_ofrecer_en_adopcion_avisa_a_las_busquedas(
    ana, con_domicilio, django_capture_on_commit_callbacks
):
    ficha = baker.make(
        FichaAnimal, especie="perro", nombre="Rex", responsable=ana, estado=Estado.REGISTRADO
    )
    baker.make(Fotografia, ficha=ficha, archivo="fichas/rex.jpg")

    with mock.patch.object(relevo, "avisar_busquedas") as avisar:
        with django_capture_on_commit_callbacks(execute=True):
            oferta.ofrecer_en_adopcion(ficha, ana)

    avisar.assert_called_once()
    assert avisar.call_args.args[0].pk == ficha.pk


def test_declarar_la_ausencia_avisa_a_las_busquedas(
    ana, con_domicilio, django_capture_on_commit_callbacks
):
    ficha = baker.make(
        FichaAnimal, especie="perro", nombre="Rex", estado=Estado.SIN_RESPONSABLE, cuidador=ana
    )

    with mock.patch.object(relevo, "avisar_busquedas") as avisar:
        with django_capture_on_commit_callbacks(execute=True):
            ausencia.declarar_ausencia(ficha)

    avisar.assert_called_once()
    assert avisar.call_args.args[0].pk == ficha.pk


def test_quien_la_tiene_a_cargo_la_declara_y_se_avisa_a_las_busquedas(
    ana, con_domicilio, django_capture_on_commit_callbacks
):
    ficha = baker.make(
        FichaAnimal, especie="perro", nombre="Rex", estado=Estado.SIN_RESPONSABLE, cuidador=ana
    )

    with mock.patch.object(relevo, "avisar_busquedas") as avisar:
        with django_capture_on_commit_callbacks(execute=True):
            ausencia.declarar_ausencia(ficha, ana)

    avisar.assert_called_once()


def test_sin_modulo_de_busquedas_publicar_no_falla(
    ana, con_domicilio, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        publicacion = servicios.alta_en_adopcion(ana, animal=ANIMAL, archivos=[crear_imagen()])

    assert publicacion.estado == Publicacion.Estado.VIGENTE
