from datetime import timedelta

import pytest
from constance import config
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone

from apps.estadisticas import grilla, servicios
from apps.moderacion.models import ReporteModeracion
from apps.publicaciones.models import Publicacion

from .conftest import CENTRO, el_dia, hacer_ficha, publicar

LEJOS = (-68.2000, -54.8300)

pytestmark = pytest.mark.django_db


@pytest.fixture
def mes():
    """Los últimos treinta días, con hoy incluido."""
    hoy = timezone.localdate()
    return servicios.Periodo(hoy - timedelta(days=29), hoy)


def fila(filas, clave):
    return next(f for f in filas if f["clave"] == clave)


# Quién las consulta


def test_consultan_la_organizacion_y_quienes_moderan(ana, moderador, organizacion):
    assert servicios.puede_consultar(moderador)
    assert servicios.puede_consultar(organizacion)
    assert not servicios.puede_consultar(ana)
    assert not servicios.puede_consultar(AnonymousUser())


def test_zoonosis_consulta_aunque_no_tenga_la_marca_de_organizacion(ana):
    ana.es_zoonosis = True

    assert servicios.puede_consultar(ana)


# Publicaciones por tipo y especie


def test_cuenta_las_publicaciones_por_tipo(mes):
    publicar("extravio")
    publicar("extravio", estado=Publicacion.Estado.RESUELTA)
    publicar("hallazgo")

    filas = servicios.por_tipo(mes)

    assert [f["clave"] for f in filas] == Publicacion.Tipo.values
    extravio = fila(filas, "extravio")
    assert (extravio["total"], extravio["vigentes"], extravio["cerradas"]) == (2, 1, 1)
    assert fila(filas, "hallazgo")["total"] == 1
    assert fila(filas, "adopcion")["total"] == 0


def test_el_periodo_incluye_el_primer_y_el_ultimo_dia_completos(mes):
    publicar(hace=0, hora=23)
    publicar(hace=29, hora=0)
    publicar(hace=30, hora=23)

    assert servicios.publicaciones(mes).count() == 2


def test_no_cuenta_las_eliminadas_por_moderacion(mes):
    publicar(estado=Publicacion.Estado.ELIMINADA)

    assert servicios.publicaciones(mes).count() == 0


def test_un_avistamiento_vencido_cuenta_como_cerrado(mes):
    config.DIAS_VIGENCIA_AVISTAMIENTO = 5
    publicar("silvestre", hace=10)
    publicar("silvestre", hace=1)

    silvestre = fila(servicios.por_tipo(mes), "silvestre")

    assert (silvestre["total"], silvestre["vigentes"], silvestre["cerradas"]) == (2, 1, 1)


def test_cuenta_por_especie_sin_la_fauna_silvestre(mes):
    publicar(especie="perro")
    publicar(especie="gato")
    publicar("peligroso", especie="")
    publicar("silvestre")

    filas = servicios.por_especie(mes)

    assert [(f["nombre"], f["total"]) for f in filas] == [
        ("Perro", 1),
        ("Gato", 1),
        ("Sin dato", 1),
    ]


# Reportes


def test_cuenta_los_reportes_por_estado(mes, ana):
    estados = ReporteModeracion.Estado
    publicacion = publicar()
    for estado in (estados.PENDIENTE, estados.RESUELTO, estados.RESUELTO):
        ReporteModeracion.objects.create(publicacion=publicacion, motivo="falso", estado=estado)
    ReporteModeracion.objects.create(
        publicacion=publicacion,
        motivo="falso",
        estado=estados.DESCARTADO,
        fecha=el_dia(mes.desde - timedelta(days=1)),
    )

    filas = servicios.reportes_por_estado(mes)

    assert [(f["clave"], f["total"]) for f in filas] == [
        ("pendiente", 1),
        ("resuelto", 2),
        ("descartado", 0),
    ]


# La grilla


def test_agrupa_por_celda_de_la_que_mas_tiene_a_la_que_menos(mes):
    publicar(punto=LEJOS)
    publicar(punto=CENTRO)
    publicar(punto=CENTRO)

    celdas = servicios.por_celda(mes)

    assert [c["total"] for c in celdas] == [2, 1]
    assert celdas[0]["codigo"] == grilla.codigo_de(*CENTRO)


def test_la_celda_contiene_al_punto_y_mide_unos_500_metros():
    limites = grilla.limites(grilla.codigo_de(*CENTRO))

    (sur, oeste), (norte, este) = limites
    assert sur <= CENTRO[1] < norte
    assert oeste <= CENTRO[0] < este
    assert (norte - sur) * 111_320 == pytest.approx(500, abs=1)


@pytest.mark.parametrize("codigo", ["", "x", "1", "1-", "a-b", "-1-2", "9999-1", "1-2-3"])
def test_un_codigo_que_no_existe_no_tiene_limites(codigo):
    assert grilla.limites(codigo) is None


# Las fichas detrás de los indicadores


def test_las_fichas_de_un_indicador(mes, organizacion):
    perdida = hacer_ficha(nombre="Lola")
    publicar("extravio", ficha=perdida)
    publicar("extravio", ficha=perdida)
    publicar("hallazgo", ficha=hacer_ficha(nombre="Rocco"))
    publicar("extravio")

    fichas, privadas = servicios.fichas(mes, organizacion, tipo="extravio")

    assert (list(fichas), privadas) == ([perdida], 0)


def test_las_fichas_de_una_especie_y_de_una_celda(mes, organizacion):
    cerca = hacer_ficha()
    publicar(ficha=cerca, especie="gato", punto=CENTRO)
    publicar(ficha=hacer_ficha(), especie="gato", punto=LEJOS)
    publicar(ficha=hacer_ficha(), especie="perro", punto=CENTRO)

    fichas, _ = servicios.fichas(mes, organizacion, especie="gato", celda=grilla.codigo_de(*CENTRO))

    assert list(fichas) == [cerca]


def test_la_organizacion_no_ve_las_privadas_pero_sabe_cuantas_son(mes, organizacion, moderador):
    privada = hacer_ficha(es_privada=True)
    publicar(ficha=privada)

    assert servicios.fichas(mes, organizacion) == ([], 1)
    assert servicios.fichas(mes, moderador) == ([privada], 0)
