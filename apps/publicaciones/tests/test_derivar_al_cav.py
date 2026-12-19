import pytest
from django.urls import reverse

from apps.publicaciones import servicios
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Tipo = Publicacion.Tipo
TITULO = "Enviar al Centro de Atención Vecinal"


def detalle(cliente, publicacion):
    return cliente.get(reverse("publicaciones:detalle", args=[publicacion.pk])).content.decode()


def peligroso(autor, **campos):
    return hacer_publicacion(
        autor,
        tipo=Tipo.PELIGROSO,
        cantidad_estimada=3,
        especie="perro",
        estado_aparente="agresivos",
        descripcion="Andan en manada",
        **campos,
    )


def test_el_autor_ve_los_canales_y_el_boton_ya_lo_envie(entrar, ana):
    publicacion = peligroso(ana)

    contenido = detalle(entrar(ana), publicacion)

    assert TITULO in contenido
    assert "Ya lo envié" in contenido
    assert reverse("publicaciones:marcar_derivado", args=[publicacion.pk]) in contenido


def test_otra_persona_no_ve_los_canales(entrar, ana, beto):
    publicacion = peligroso(ana)

    assert TITULO not in detalle(entrar(beto), publicacion)


def test_un_visitante_no_ve_los_canales(client, ana):
    publicacion = peligroso(ana)

    assert TITULO not in detalle(client, publicacion)


def test_ya_derivado_se_muestran_los_canales_sin_el_boton(entrar, ana):
    publicacion = peligroso(ana, derivado_al_cav=True)

    contenido = detalle(entrar(ana), publicacion)

    assert TITULO in contenido
    assert "Ya lo envié" not in contenido


def test_un_avistamiento_resuelto_ya_no_se_deriva(entrar, ana):
    publicacion = peligroso(ana, estado=Publicacion.Estado.RESUELTA)

    assert TITULO not in detalle(entrar(ana), publicacion)


def test_el_texto_preparado_lleva_cantidad_especie_situacion_ubicacion_y_descripcion(ana):
    publicacion = peligroso(ana)

    texto = servicios.texto_para_el_cav(publicacion)

    assert "animal peligroso: 3 animal(es), perro" in texto
    assert "Situación: agresivos" in texto
    assert "openstreetmap.org" in texto
    assert "Andan en manada" in texto


def test_el_texto_del_silvestre_lo_dice(ana):
    publicacion = hacer_publicacion(ana, tipo=Tipo.SILVESTRE)

    assert servicios.texto_para_el_cav(publicacion).startswith("Avistamiento de fauna silvestre")


def test_un_extravio_no_se_deriva(ana):
    extravio = hacer_publicacion(ana, tipo=Tipo.EXTRAVIO)

    assert not servicios.puede_derivar(extravio, ana)


def test_el_flujo_completo_marca_y_oculta_el_boton(entrar, ana):
    publicacion = peligroso(ana)
    cliente = entrar(ana)

    cliente.post(reverse("publicaciones:marcar_derivado", args=[publicacion.pk]))

    assert "Ya lo envié" not in detalle(cliente, publicacion)
    publicacion.refresh_from_db()
    assert publicacion.derivado_al_cav
