from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone

from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

CALOR = reverse("mapa:calor")
Tipo, Estado = Publicacion.Tipo, Publicacion.Estado

pytestmark = pytest.mark.django_db


def pedir(client, **parametros):
    return client.get(CALOR, parametros)


def hace(dias):
    return timezone.now() - timedelta(days=dias)


# Qué publicaciones suma


def test_por_defecto_suma_todo_el_historico(client, ana):
    punto = {"ubicacion": Point(-68.3041, -54.8021, srid=4326)}
    hacer_publicacion(ana, **punto, fecha=hace(900))
    hacer_publicacion(ana, **punto, estado=Estado.RESUELTA)
    hacer_publicacion(ana, **punto, tipo=Tipo.PELIGROSO, fecha=hace(400))  # vencido
    hacer_publicacion(ana, **punto, tipo=Tipo.HALLAZGO)

    respuesta = pedir(client)

    assert respuesta.status_code == 200
    assert respuesta.json() == {"total": 4, "puntos": [[-54.802, -68.304, 4]]}


@pytest.mark.parametrize(
    "campos",
    [
        {"estado": Estado.ELIMINADA},
        {"tipo": Tipo.ADOPCION},
        {"tipo": Tipo.TRANSITO},
        {"tipo": Tipo.SILVESTRE},
    ],
)
def test_suma_solo_los_casos_de_la_calle_sin_los_eliminados(client, ana, campos):
    hacer_publicacion(ana, **campos)

    assert pedir(client).json() == {"total": 0, "puntos": []}


def test_junta_los_puntos_cercanos_y_no_dice_que_publicacion_es(client, ana):
    hacer_publicacion(ana, ubicacion=Point(-68.30401, -54.80249, srid=4326))
    hacer_publicacion(ana, ubicacion=Point(-68.30399, -54.80231, srid=4326))
    hacer_publicacion(ana, ubicacion=Point(-68.2500, -54.8100, srid=4326))

    datos = pedir(client).json()

    assert sorted(datos["puntos"]) == [[-54.81, -68.25, 1], [-54.802, -68.304, 2]]
    assert datos.keys() == {"total", "puntos"}


# El período


def test_un_periodo_predefinido(client, ana):
    hacer_publicacion(ana, fecha=hace(10))
    hacer_publicacion(ana, fecha=hace(60))

    assert pedir(client, periodo="30").json()["total"] == 1
    assert pedir(client, periodo="90").json()["total"] == 2
    assert pedir(client, periodo="todo").json()["total"] == 2


def test_un_rango_de_fechas_incluye_los_dos_extremos(client, ana):
    for dias in (5, 10, 15, 20):
        hacer_publicacion(ana, fecha=hace(dias))
    desde, hasta = (timezone.localdate(hace(dias)).isoformat() for dias in (15, 10))

    assert pedir(client, periodo="rango", desde=desde, hasta=hasta).json()["total"] == 2


@pytest.mark.parametrize(
    "parametros",
    [
        {"periodo": "rango", "desde": "2026-02-10", "hasta": "2026-01-05"},
        {"periodo": "rango"},
        {"periodo": "rango", "desde": "abc", "hasta": "2026-01-05"},
        {"periodo": "ayer"},
    ],
)
def test_un_rango_invalido_da_el_error(client, parametros):
    respuesta = pedir(client, **parametros)

    assert respuesta.status_code == 400
    assert respuesta.json() == {"error": "Rango de fechas inválido"}


@pytest.mark.parametrize("parametros", [{}, {"periodo": "30"}])
def test_sin_elegir_un_rango_una_fecha_mal_escrita_no_cuenta(client, ana, parametros):
    hacer_publicacion(ana)

    respuesta = pedir(client, desde="abc", **parametros)

    assert respuesta.status_code == 200
    assert respuesta.json()["total"] == 1


def test_solo_acepta_get(client):
    assert client.post(CALOR).status_code == 405


# La pantalla


def test_el_mapa_ofrece_la_capa_apagada_con_sus_periodos(client):
    respuesta = client.get(reverse("mapa:mapa"))

    html = respuesta.content.decode()
    assert "Mapa de calor" in html
    assert 'id="calor-activo"' in html
    casilla = html[html.rindex("<input", 0, html.index('id="calor-activo"')) :]
    assert "checked" not in casilla[: casilla.index(">")]
    assert "Todo el histórico" in html
    assert "js/calor.js" in html
    assert respuesta.context["capas_config"]["calor_url"] == CALOR


def test_el_periodo_no_cambia_las_demas_capas(client, ana):
    publicacion = hacer_publicacion(ana, fecha=hace(60))

    puntos = client.get(reverse("mapa:datos"), {"periodo": "30"}).json()["features"]

    assert [p["properties"]["id"] for p in puntos] == [publicacion.pk]
