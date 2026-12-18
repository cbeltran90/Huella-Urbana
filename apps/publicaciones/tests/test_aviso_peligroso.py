import pytest
from django.contrib.gis.geos import Point
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta
from apps.mapa import capas
from apps.notificaciones.models import Notificacion
from apps.notificaciones.preferencias import recibe_push
from apps.publicaciones import avisos, servicios
from apps.publicaciones.models import Publicacion

from .conftest import crear_imagen, hacer_publicacion

pytestmark = pytest.mark.django_db

Tipo = Publicacion.Tipo
PUNTO = Point(-68.3, -54.8, srid=4326)


def publicar(usuario, **campos):
    datos = {"archivo": crear_imagen(), "punto": PUNTO, "cantidad": 1, "especie": "perro"}
    return servicios.publicar_peligroso(usuario, **{**datos, **campos})


def usuario_con(estado, nombre):
    return baker.make(
        "cuentas.Usuario",
        estado_cuenta=estado,
        nombre_usuario=nombre,
        email=f"{nombre}@ejemplo.com",
    )


def test_el_aviso_llega_a_todos_los_usuarios_activos_menos_al_autor(ana, beto):
    pendiente = usuario_con(EstadoCuenta.PENDIENTE, "pendiente")

    publicacion = publicar(ana)

    avisados = set(
        Notificacion.objects.filter(publicacion=publicacion).values_list("usuario", flat=True)
    )
    assert avisados == {beto.pk}
    assert pendiente.pk not in avisados


def test_el_aviso_dice_el_tipo_y_abre_la_publicacion(ana, beto):
    publicacion = publicar(ana, cantidad=4)

    aviso = Notificacion.objects.get(usuario=beto)

    assert aviso.tipo == Notificacion.Tipo.AVISTAMIENTO_PELIGROSO
    assert aviso.publicacion == publicacion
    assert "4" in aviso.mensaje


def test_quien_desactivo_el_tipo_no_recibe_el_push_pero_si_el_aviso(ana, beto):
    from apps.notificaciones.preferencias import guardar_preferencias

    guardar_preferencias(beto, set(Notificacion.Tipo.values) - {"avistamiento_peligroso"})

    publicar(ana)

    assert Notificacion.objects.filter(usuario=beto).count() == 1  # queda en el centro
    assert not recibe_push(beto, Notificacion.Tipo.AVISTAMIENTO_PELIGROSO)


def test_sin_otros_usuarios_no_avisa_a_nadie(ana):
    publicacion = hacer_publicacion(ana, tipo=Tipo.PELIGROSO)

    assert avisos.avisar_peligroso(publicacion) == 0


def test_el_peligroso_vigente_aparece_en_la_capa_peligrosos(ana):
    peligroso = hacer_publicacion(ana, tipo=Tipo.PELIGROSO)
    silvestre = hacer_publicacion(ana, tipo=Tipo.SILVESTRE)

    puntos = {p["properties"]["id"]: p["properties"]["capa"] for p in capas.geojson()["features"]}

    assert puntos == {peligroso.pk: "peligrosos"}
    assert silvestre.pk not in puntos
