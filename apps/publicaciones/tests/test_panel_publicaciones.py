from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import Rol
from apps.moderacion import reportes
from apps.moderacion.models import ReporteModeracion
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Tipo = Publicacion.Tipo
Estado = Publicacion.Estado


@pytest.fixture
def moderadora(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com",
        "Moderadora",
        "clave-de-prueba-1",
        estado_cuenta="activa",
        rol=Rol.MODERADOR,
    )


@pytest.fixture
def publicaciones(ana, beto):
    ahora = timezone.now()
    return {
        "extravio": hacer_publicacion(
            ana, tipo=Tipo.EXTRAVIO, descripcion="Perro marrón", fecha=ahora - timedelta(hours=3)
        ),
        "peligroso": hacer_publicacion(
            beto, tipo=Tipo.PELIGROSO, descripcion="Jauría", fecha=ahora - timedelta(hours=2)
        ),
        "eliminada": hacer_publicacion(
            ana,
            tipo=Tipo.HALLAZGO,
            descripcion="Gata blanca",
            estado=Estado.ELIMINADA,
            fecha=ahora - timedelta(hours=1),
            fecha_eliminacion=ahora,
        ),
    }


def listar(cliente, **filtros):
    respuesta = cliente.get(reverse("panel:publicaciones"), filtros)
    return [p.descripcion for p in respuesta.context["publicaciones"]]


def test_lista_todas_de_la_mas_nueva_a_la_mas_vieja(entrar, moderadora, publicaciones):
    assert listar(entrar(moderadora)) == ["Gata blanca", "Jauría", "Perro marrón"]


def test_filtra_por_tipo_y_estado(entrar, moderadora, publicaciones):
    cliente = entrar(moderadora)

    assert listar(cliente, tipo=Tipo.PELIGROSO) == ["Jauría"]
    assert listar(cliente, estado=Estado.ELIMINADA) == ["Gata blanca"]


def test_busca_por_descripcion_o_autor(entrar, moderadora, publicaciones, beto):
    cliente = entrar(moderadora)

    assert listar(cliente, q="marrón") == ["Perro marrón"]
    assert listar(cliente, q=beto.nombre_usuario) == ["Jauría"]


def test_un_filtro_que_no_existe_muestra_todas(entrar, moderadora, publicaciones):
    assert len(listar(entrar(moderadora), tipo="inventado")) == 3


def test_el_buscador_dice_mascota(entrar, moderadora, publicaciones):
    contenido = entrar(moderadora).get(reverse("panel:publicaciones")).content.decode()

    assert "Descripción, mascota o autor" in contenido


def test_cuenta_los_reportes_pendientes(entrar, moderadora, publicaciones, ana, beto):
    reportes.reportar(ana, publicaciones["peligroso"], ReporteModeracion.Motivo.FALSO)

    contenido = entrar(moderadora).get(reverse("panel:publicaciones")).content.decode()

    assert "1 reporte pendiente" in contenido


def test_la_eliminada_no_enlaza_a_su_pagina(entrar, moderadora, publicaciones):
    contenido = entrar(moderadora).get(reverse("panel:publicaciones")).content.decode()

    eliminada = reverse("publicaciones:detalle", args=[publicaciones["eliminada"].pk])
    vigente = reverse("publicaciones:detalle", args=[publicaciones["peligroso"].pk])
    assert f'href="{eliminada}"' not in contenido
    assert f'href="{vigente}"' in contenido
    assert "Eliminada el" in contenido


def test_es_solo_de_consulta(entrar, moderadora, publicaciones):
    contenido = entrar(moderadora).get(reverse("panel:publicaciones")).content.decode()

    assert "Eliminar" not in contenido


def test_un_registrado_no_entra(entrar, ana):
    assert entrar(ana).get(reverse("panel:publicaciones")).status_code == 404
