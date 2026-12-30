from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.cuentas.models import Rol
from apps.fichas.models import FichaAnimal
from apps.imagenes.procesamiento import ImagenInvalida
from apps.mapa import capas
from apps.notificaciones.models import Notificacion
from apps.publicaciones import avistamientos, servicios
from apps.publicaciones.models import Publicacion

from .conftest import crear_imagen, hacer_publicacion

pytestmark = pytest.mark.django_db

PUNTO = Point(-68.3, -54.8, srid=4326)
Tipo = Publicacion.Tipo


def publicar(usuario, **campos):
    datos = {"archivo": crear_imagen(), "punto": PUNTO, "cantidad": 2}
    return servicios.publicar_silvestre(usuario, **{**datos, **campos})


def datos_del_formulario(**extra):
    return {
        "foto": crear_imagen(),
        "latitud": -54.8,
        "longitud": -68.3,
        "cantidad_estimada": 2,
        "descripcion": "Parece un zorro",
        **extra,
    }


def moderador(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com",
        "Moderadora",
        "clave-de-prueba-1",
        estado_cuenta="activa",
        rol=Rol.MODERADOR,
    )


def test_se_guarda_sin_ficha_con_la_foto_propia_y_sin_avisar_a_nadie(ana, beto):
    publicacion = publicar(ana, descripcion="Parece un zorro")

    assert publicacion.tipo == Tipo.SILVESTRE
    assert publicacion.ficha is None
    assert publicacion.cantidad_estimada == 2
    assert publicacion.fotografias.count() == 1
    assert not FichaAnimal.objects.exists()
    assert not Notificacion.objects.exists()


def test_no_aparece_en_el_mapa(ana):
    publicar(ana)

    assert capas.geojson()["features"] == []


def test_una_foto_invalida_no_deja_nada_a_medias(ana):
    with pytest.raises(ImagenInvalida):
        publicar(ana, archivo=SimpleUploadedFile("x.txt", b"no es una imagen"))

    assert not Publicacion.objects.exists()


def test_la_vista_guarda_y_lleva_al_detalle(entrar, ana):
    respuesta = entrar(ana).post(
        reverse("publicaciones:publicar_silvestre"), datos_del_formulario()
    )

    publicacion = Publicacion.objects.get(tipo=Tipo.SILVESTRE)
    assert respuesta.status_code == 302
    assert respuesta.url == reverse("publicaciones:detalle", args=[publicacion.pk])


def test_la_pantalla_muestra_la_recomendacion_y_los_numeros(entrar, ana):
    contenido = entrar(ana).get(reverse("publicaciones:publicar_silvestre")).content.decode()

    assert "No intervengas" in contenido
    assert "103" in contenido
    assert "911" in contenido


def test_la_vista_exige_foto_y_ubicacion(entrar, ana):
    datos = datos_del_formulario()
    del datos["foto"], datos["latitud"]

    respuesta = entrar(ana).post(reverse("publicaciones:publicar_silvestre"), datos)

    assert respuesta.status_code == 200
    assert not Publicacion.objects.exists()


def test_solo_lo_ven_el_autor_y_los_moderadores(client, entrar, ana, beto, django_user_model):
    publicacion = publicar(ana)
    url = reverse("publicaciones:detalle", args=[publicacion.pk])

    assert entrar(ana).get(url).status_code == 200
    assert entrar(moderador(django_user_model)).get(url).status_code == 200
    assert entrar(beto).get(url).status_code == 404
    client.logout()
    assert client.get(url).status_code == 404


def test_el_listado_de_silvestres_es_solo_de_moderadores(entrar, ana, django_user_model):
    publicar(ana)
    url = reverse("panel:silvestres")

    assert entrar(ana).get(url).status_code == 404
    respuesta = entrar(moderador(django_user_model)).get(url)
    assert respuesta.status_code == 200
    assert "2 animal(es)" in respuesta.content.decode()


def test_el_listado_de_silvestres_no_muestra_los_vencidos(entrar, ana, django_user_model):
    publicar(ana)
    vencido = publicar(ana, cantidad=5)
    Publicacion.objects.filter(pk=vencido.pk).update(
        fecha=avistamientos.limite_de_vigencia() - timedelta(days=1)
    )

    respuesta = entrar(moderador(django_user_model)).get(reverse("panel:silvestres"))

    contenido = respuesta.content.decode()
    assert "2 animal(es)" in contenido
    assert "5 animal(es)" not in contenido


def test_el_autor_declara_haberlo_enviado(entrar, ana):
    publicacion = publicar(ana)

    respuesta = entrar(ana).post(reverse("publicaciones:marcar_derivado", args=[publicacion.pk]))

    publicacion.refresh_from_db()
    assert respuesta.status_code == 302
    assert publicacion.derivado_al_cav


def test_otra_persona_no_puede_marcarlo_como_derivado(entrar, ana, beto):
    publicacion = publicar(ana)

    respuesta = entrar(beto).post(reverse("publicaciones:marcar_derivado", args=[publicacion.pk]))

    publicacion.refresh_from_db()
    assert respuesta.status_code == 404
    assert not publicacion.derivado_al_cav


def test_tambien_se_marca_un_peligroso_pero_no_un_extravio(ana):
    peligroso = hacer_publicacion(ana, tipo=Tipo.PELIGROSO)
    extravio = hacer_publicacion(ana, tipo=Tipo.EXTRAVIO)

    assert servicios.marcar_derivado(peligroso, ana)
    assert not servicios.marcar_derivado(extravio, ana)


def test_sin_marcar_el_avistamiento_queda_publicado_igual(ana):
    publicacion = publicar(ana)

    assert publicacion.estado == Publicacion.Estado.VIGENTE
    assert not publicacion.derivado_al_cav
