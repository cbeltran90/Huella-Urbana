from datetime import timedelta

import pytest
from constance.test import override_config
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker

from apps.cuentas.models import Rol
from apps.fichas.models import FichaAnimal
from apps.mapa import capas
from apps.publicaciones import avistamientos
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Tipo = Publicacion.Tipo
Estado = Publicacion.Estado


def moderador(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com",
        "Moderadora",
        "clave-de-prueba-1",
        estado_cuenta="activa",
        rol=Rol.MODERADOR,
    )


def con_antiguedad(publicacion, dias):
    Publicacion.objects.filter(pk=publicacion.pk).update(
        fecha=timezone.now() - timedelta(days=dias)
    )
    publicacion.refresh_from_db()
    return publicacion


def url_cerrar(publicacion):
    return reverse("publicaciones:cerrar_avistamiento", args=[publicacion.pk])


def test_el_autor_cierra_su_avistamiento_con_fecha_de_cierre(entrar, ana):
    peligroso = hacer_publicacion(ana, tipo=Tipo.PELIGROSO)

    respuesta = entrar(ana).post(url_cerrar(peligroso))

    peligroso.refresh_from_db()
    assert respuesta.status_code == 302
    assert respuesta.url == reverse("publicaciones:mis_publicaciones")
    assert peligroso.estado == Estado.RESUELTA
    assert peligroso.fecha_cierre is not None


def test_cerrado_sale_de_la_capa_del_mapa(entrar, ana):
    peligroso = hacer_publicacion(ana, tipo=Tipo.PELIGROSO)
    assert len(capas.geojson()["features"]) == 1

    entrar(ana).post(url_cerrar(peligroso))

    assert capas.geojson()["features"] == []


def test_un_moderador_cierra_cualquier_avistamiento(entrar, ana, django_user_model):
    silvestre = hacer_publicacion(ana, tipo=Tipo.SILVESTRE)

    respuesta = entrar(moderador(django_user_model)).post(url_cerrar(silvestre))

    silvestre.refresh_from_db()
    assert respuesta.status_code == 302
    assert silvestre.estado == Estado.RESUELTA


def test_otra_persona_no_puede_cerrarlo(entrar, ana, beto):
    peligroso = hacer_publicacion(ana, tipo=Tipo.PELIGROSO)

    respuesta = entrar(beto).post(url_cerrar(peligroso))

    peligroso.refresh_from_db()
    assert respuesta.status_code == 404
    assert peligroso.estado == Estado.VIGENTE


def test_el_cierre_no_se_ofrece_a_otra_persona_en_el_detalle(entrar, ana, beto):
    peligroso = hacer_publicacion(ana, tipo=Tipo.PELIGROSO)

    contenido = entrar(beto).get(reverse("publicaciones:detalle", args=[peligroso.pk])).content
    assert "Cerrar avistamiento" not in contenido.decode()
    contenido = entrar(ana).get(reverse("publicaciones:detalle", args=[peligroso.pk])).content
    assert "Cerrar avistamiento" in contenido.decode()


def test_un_extravio_o_un_avistamiento_ya_cerrado_no_se_cierran(entrar, ana):
    extravio = hacer_publicacion(ana, tipo=Tipo.EXTRAVIO)
    cerrado = hacer_publicacion(ana, tipo=Tipo.PELIGROSO, estado=Estado.RESUELTA)
    cliente = entrar(ana)

    assert cliente.post(url_cerrar(extravio)).status_code == 404
    assert cliente.post(url_cerrar(cerrado)).status_code == 404


def test_cerrar_no_toca_el_extravio_vigente_de_la_ficha(ana):
    ficha = baker.make(FichaAnimal, especie="perro", responsable=ana)
    extravio = hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)
    peligroso = hacer_publicacion(ana, tipo=Tipo.PELIGROSO, ficha=ficha)

    avistamientos.cerrar(peligroso, ana)

    extravio.refresh_from_db()
    assert extravio.estado == Estado.VIGENTE


def test_mis_publicaciones_ofrece_cerrar_un_avistamiento(entrar, ana):
    peligroso = hacer_publicacion(ana, tipo=Tipo.PELIGROSO)

    contenido = entrar(ana).get(reverse("publicaciones:mis_publicaciones")).content.decode()

    assert url_cerrar(peligroso) in contenido


def test_un_avistamiento_pasado_el_plazo_caduca_sin_cambiar_de_estado(ana):
    reciente = hacer_publicacion(ana, tipo=Tipo.PELIGROSO)
    viejo = con_antiguedad(hacer_publicacion(ana, tipo=Tipo.PELIGROSO), 16)

    assert not avistamientos.esta_caducado(reciente)
    assert avistamientos.esta_caducado(viejo)
    assert viejo.estado == Estado.VIGENTE  # la caducidad se calcula, no se guarda
    assert [p["properties"]["id"] for p in capas.geojson()["features"]] == [reciente.pk]


@override_config(DIAS_VIGENCIA_AVISTAMIENTO=30)
def test_el_plazo_sale_del_parametro(ana):
    con_antiguedad(hacer_publicacion(ana, tipo=Tipo.PELIGROSO), 16)

    assert len(capas.geojson()["features"]) == 1


def test_el_plazo_no_afecta_a_perdidos_ni_a_adopcion(ana):
    con_antiguedad(hacer_publicacion(ana, tipo=Tipo.EXTRAVIO), 90)
    con_antiguedad(hacer_publicacion(ana, tipo=Tipo.ADOPCION), 90)

    assert len(capas.geojson()["features"]) == 2


def test_el_detalle_avisa_que_caduco(entrar, ana):
    viejo = con_antiguedad(hacer_publicacion(ana, tipo=Tipo.PELIGROSO), 20)

    contenido = entrar(ana).get(reverse("publicaciones:detalle", args=[viejo.pk])).content

    assert "ya caducó" in contenido.decode()


@pytest.mark.parametrize("pantalla", ["publicar_peligroso", "publicar_silvestre"])
def test_la_pantalla_tiene_un_solo_par_de_campos_de_ubicacion(entrar, ana, pantalla):
    contenido = entrar(ana).get(reverse(f"publicaciones:{pantalla}")).content.decode()

    assert contenido.count('name="latitud"') == 1
    assert contenido.count('name="longitud"') == 1
    assert "Latitud" not in contenido
    assert "les llega a todos" not in contenido
