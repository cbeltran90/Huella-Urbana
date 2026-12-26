"""Datos de prueba de la segunda etapa: contenidos, comederos, favoritos, búsquedas e histórico."""

from datetime import timedelta
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.core.management import call_command
from django.utils import timezone
from model_bakery import baker

from apps.busquedas.models import BusquedaGuardada
from apps.contenidos import caniles, novedades
from apps.contenidos.models import ContactoUtil, ContenidoInformativo, EstadoCanil
from apps.core.datos_prueba.historico import CANTIDAD
from apps.core.datos_prueba.personas import PERSONAS
from apps.core.datos_prueba.vaciar import vaciar_base
from apps.cuentas import geo
from apps.denuncias.models import DenunciaMaltrato
from apps.estadisticas import servicios as estadisticas
from apps.favoritos.models import Favorito
from apps.fichas.models import FichaAnimal
from apps.mapa import calor
from apps.mapa.models import ComederoBebedero
from apps.publicaciones.models import Publicacion
from apps.transito.models import Alojamiento, HitoSanitario, MovimientoPuntos, PerfilTransito

PUNTO = Point(-68.31129, -54.80670, srid=4326)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_temporal(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def usuario(clave):
    return get_user_model().objects.get(email=PERSONAS[clave].email)


def cargar_datos_prueba():
    call_command("cargar_datos_prueba", password="clave-de-prueba", stdout=StringIO())


# Vaciar la base


def test_vaciar_funciona_con_puntos_e_hitos_de_un_hogar():
    hogar = baker.make(PerfilTransito)
    ficha = baker.make(FichaAnimal, especie="perro")
    alojamiento = baker.make(Alojamiento, ficha=ficha, hogar=hogar)
    hito = baker.make(HitoSanitario, ficha=ficha, hogar=hogar, alojamiento=alojamiento)
    MovimientoPuntos.objects.create(hogar=hogar, concepto="hito_sanitario", puntos=5, hito=hito)

    vaciar_base()

    for modelo in (MovimientoPuntos, HitoSanitario, Alojamiento, FichaAnimal, PerfilTransito):
        assert not modelo.objects.exists(), modelo


def test_vaciar_borra_lo_que_no_depende_de_una_cuenta():
    admin = get_user_model().objects.create_superuser("admin@example.com", "admin", "clave")
    baker.make(ContactoUtil)
    baker.make(ContenidoInformativo, autor=admin)
    baker.make(EstadoCanil, actualizado_por=admin)
    baker.make(ComederoBebedero, ubicacion=PUNTO)
    baker.make(DenunciaMaltrato, usuario=admin, ubicacion=PUNTO)
    baker.make(BusquedaGuardada, usuario=admin, especie="perro")

    vaciar_base()

    for modelo in (
        ContactoUtil,
        ContenidoInformativo,
        EstadoCanil,
        ComederoBebedero,
        DenunciaMaltrato,
        BusquedaGuardada,
    ):
        assert not modelo.objects.exists(), modelo
    assert get_user_model().objects.get() == admin


# Los datos realistas


def test_los_datos_de_prueba_incluyen_la_segunda_etapa_sin_repetir():
    cargar_datos_prueba()
    cargar_datos_prueba()

    assert estadisticas.puede_consultar(usuario("refugio"))
    assert caniles.puede_actualizar(usuario("zoonosis"))
    assert EstadoCanil.objects.count() == 1
    assert ContactoUtil.objects.count() == 4
    assert novedades.listado().count() == 2
    assert novedades.alertas_vigentes().count() == 1
    assert ComederoBebedero.objects.count() == 3
    assert Favorito.objects.get(usuario=usuario("julieta")).ficha.nombre == "Rocky"
    assert BusquedaGuardada.objects.filter(usuario=usuario("nicolas")).count() == 1


# El histórico


@pytest.mark.parametrize(
    "cargar",
    [cargar_datos_prueba, lambda: call_command("cargar_demo_estadisticas", stdout=StringIO())],
)
def test_el_historico_da_que_mostrar_a_las_estadisticas_y_al_mapa_de_calor(cargar):
    cargar()
    cantidad = Publicacion.objects.count()
    cargar()

    assert Publicacion.objects.count() == cantidad >= CANTIDAD
    hoy = timezone.localdate()
    anio = estadisticas.Periodo(hoy - timedelta(days=364), hoy)
    assert all(
        fila["total"]
        for fila in estadisticas.por_tipo(anio)
        if fila["clave"] in ("extravio", "hallazgo", "peligroso", "silvestre")
    )
    assert len(estadisticas.por_celda(anio)) >= 10
    mes = estadisticas.Periodo(hoy - timedelta(days=29), hoy)
    assert 0 < sum(n for *_, n in calor.puntos(mes)) < sum(n for *_, n in calor.puntos())


def test_el_historico_esta_cerrado_y_dentro_de_ushuaia():
    call_command("cargar_demo_estadisticas", stdout=StringIO())

    assert Publicacion.objects.count() == CANTIDAD
    for publicacion in Publicacion.objects.all():
        assert publicacion.estado == Publicacion.Estado.RESUELTA
        assert publicacion.fecha < timezone.now()
        assert geo.en_zona(publicacion.ubicacion.x, publicacion.ubicacion.y)
