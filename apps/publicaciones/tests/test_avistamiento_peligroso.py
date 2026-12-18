import pytest
from django.contrib.gis.geos import Point
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.fichas.comparacion import buscar_candidatas
from apps.fichas.models import FichaAnimal
from apps.imagenes.procesamiento import ImagenInvalida
from apps.publicaciones import servicios
from apps.publicaciones.models import Publicacion

from .conftest import crear_imagen, hacer_publicacion

pytestmark = pytest.mark.django_db

PUNTO = Point(-68.3, -54.8, srid=4326)
Tipo = Publicacion.Tipo


def publicar(usuario, **campos):
    datos = {"archivo": crear_imagen(), "punto": PUNTO, "cantidad": 1, "especie": "perro"}
    return servicios.publicar_peligroso(usuario, **{**datos, **campos})


def test_un_solo_perro_crea_una_ficha_sin_responsable(ana):
    publicacion = publicar(ana, estado_aparente="agresivo", descripcion="Ladra y muerde")

    ficha = publicacion.ficha
    assert publicacion.tipo == Tipo.PELIGROSO
    assert publicacion.ubicacion.equals_exact(PUNTO, 1e-9)  # la ubicación exacta
    assert publicacion.cantidad_estimada == 1
    assert ficha.estado == FichaAnimal.Estado.SIN_RESPONSABLE
    assert ficha.cuidador is None  # nadie a cargo: no pasa sola a adopción
    assert ficha.fotografias.count() == 1


def test_una_jauria_es_una_sola_publicacion_sin_fichas(ana):
    publicacion = publicar(ana, cantidad=5)

    assert publicacion.ficha is None
    assert publicacion.cantidad_estimada == 5
    assert publicacion.fotografias.count() == 1
    assert not FichaAnimal.objects.exists()


def test_sin_saber_la_especie_no_hay_ficha(ana):
    publicacion = publicar(ana, especie="")

    assert publicacion.ficha is None
    assert publicacion.fotografias.count() == 1


def test_una_foto_invalida_no_deja_nada_a_medias(ana):
    no_es_imagen = SimpleUploadedFile("x.txt", b"esto no es una imagen")

    with pytest.raises(ImagenInvalida):
        publicar(ana, archivo=no_es_imagen)

    assert not Publicacion.objects.exists()
    assert not FichaAnimal.objects.exists()


def test_un_peligroso_se_compara_con_las_fichas_con_extravio(ana, beto):
    perdida = FichaAnimal.objects.create(
        especie="perro", color="negro", tamano="mediano", responsable=ana
    )
    hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=perdida)
    avistamiento = hacer_publicacion(
        beto, tipo=Tipo.PELIGROSO, especie="perro", color="negro", tamano="mediano"
    )

    assert [ficha for ficha, _, _ in buscar_candidatas(avistamiento)] == [perdida]


def datos_del_formulario(**extra):
    return {
        "foto": crear_imagen(),
        "latitud": -54.8,
        "longitud": -68.3,
        "cantidad_estimada": 3,
        "especie": "perro",
        **extra,
    }


def test_la_vista_publica_y_lleva_al_detalle(entrar, ana):
    respuesta = entrar(ana).post(
        reverse("publicaciones:publicar_peligroso"), datos_del_formulario()
    )

    publicacion = Publicacion.objects.get(tipo=Tipo.PELIGROSO)
    assert respuesta.status_code == 302
    assert respuesta.url == reverse("publicaciones:detalle", args=[publicacion.pk])


def test_la_vista_exige_foto_y_ubicacion(entrar, ana):
    datos = datos_del_formulario()
    del datos["foto"], datos["latitud"]

    respuesta = entrar(ana).post(reverse("publicaciones:publicar_peligroso"), datos)

    contenido = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert "Subí una foto del animal" in contenido
    assert "Indicá dónde lo viste" in contenido
    assert not Publicacion.objects.exists()


def test_la_vista_rechaza_el_texto_ofensivo(entrar, ana, monkeypatch):
    from apps.publicaciones import forms

    monkeypatch.setattr(forms.NoOfensivo, "__call__", lambda self, valor: _rechazar(valor))

    respuesta = entrar(ana).post(
        reverse("publicaciones:publicar_peligroso"), datos_del_formulario(descripcion="x")
    )

    assert respuesta.status_code == 200
    assert not Publicacion.objects.exists()


def _rechazar(valor):
    from django.core.exceptions import ValidationError

    raise ValidationError("Texto ofensivo")


def test_hay_que_iniciar_sesion(client):
    respuesta = client.get(reverse("publicaciones:publicar_peligroso"))

    assert respuesta.status_code in (302, 403)


def test_el_detalle_muestra_la_cantidad_y_la_foto(client, ana):
    publicacion = publicar(ana, cantidad=4)

    respuesta = client.get(reverse("publicaciones:detalle", args=[publicacion.pk]))

    contenido = respuesta.content.decode()
    assert "Cantidad estimada" in contenido
    assert "<img" in contenido
