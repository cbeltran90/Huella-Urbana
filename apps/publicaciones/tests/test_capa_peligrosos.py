import pytest

from apps.mapa import capas
from apps.notificaciones.models import Notificacion
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Tipo = Publicacion.Tipo


def test_el_peligroso_vigente_aparece_en_la_capa_peligrosos(ana):
    peligroso = hacer_publicacion(ana, tipo=Tipo.PELIGROSO)
    hacer_publicacion(ana, tipo=Tipo.SILVESTRE)

    puntos = {p["properties"]["id"]: p["properties"]["capa"] for p in capas.geojson()["features"]}

    assert puntos == {peligroso.pk: "peligrosos"}


def test_un_peligroso_resuelto_ya_no_aparece(ana):
    hacer_publicacion(ana, tipo=Tipo.PELIGROSO, estado=Publicacion.Estado.RESUELTA)

    assert capas.geojson()["features"] == []


def test_publicar_un_peligroso_no_notifica_a_nadie(ana, beto):
    from django.contrib.gis.geos import Point

    from apps.publicaciones import servicios

    from .conftest import crear_imagen

    servicios.publicar_peligroso(
        ana,
        archivo=crear_imagen(),
        punto=Point(-68.3, -54.8, srid=4326),
        cantidad=1,
        especie="perro",
    )

    assert not Notificacion.objects.exists()  # el CU-39 no incluye push
