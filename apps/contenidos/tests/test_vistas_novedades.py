from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.contenidos import novedades
from apps.contenidos.models import ContenidoInformativo
from apps.notificaciones.models import Notificacion

from .test_novedades import NOVEDAD, evento

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
LISTA = "contenidos:novedades"
PUBLICAR = "contenidos:publicar_novedad"

pytestmark = pytest.mark.django_db


@pytest.fixture
def entrar(client):
    def _entrar(usuario):
        client.force_login(usuario, backend=BACKEND_MODELO)
        return client

    return _entrar


def crear(**campos):
    return ContenidoInformativo.objects.create(**{**NOVEDAD, **campos})


def url(accion, contenido):
    return reverse(f"contenidos:{accion}", args=[contenido.pk])


# Consultar


def test_cualquiera_ve_el_listado_de_la_mas_nueva_a_la_mas_vieja(client):
    crear(titulo="Vieja", fecha_publicacion=timezone.now() - timedelta(days=3))
    crear(titulo="Nueva")

    respuesta = client.get(reverse(LISTA))

    assert [c.titulo for c in respuesta.context["pagina"]] == ["Nueva", "Vieja"]
    assert reverse(PUBLICAR) not in respuesta.content.decode()


def test_filtra_por_categoria(client):
    crear(titulo="Vacunas")
    crear(titulo="Ordenanza", categoria="normativa")

    pagina = client.get(reverse(LISTA), {"categoria": "normativa"}).context["pagina"]
    assert [c.titulo for c in pagina] == ["Ordenanza"]
    assert len(client.get(reverse(LISTA), {"categoria": "otra"}).context["pagina"]) == 2


def test_pagina_conservando_la_categoria(client):
    for numero in range(novedades.POR_PAGINA + 1):
        crear(titulo=f"Novedad {numero}")

    html = client.get(reverse(LISTA), {"categoria": "salud"}).content.decode()

    assert "?categoria=salud&amp;pagina=2" in html
    segunda = client.get(reverse(LISTA), {"categoria": "salud", "pagina": "2"})
    assert len(segunda.context["pagina"]) == 1


def test_el_listado_vacio_lo_avisa(client):
    assert "No hay novedades ni eventos." in client.get(reverse(LISTA)).content.decode()


def test_la_novedad_muestra_su_contenido_y_la_fuente(client):
    html = client.get(url("novedad", crear())).content.decode()

    assert "Gratis en todos los barrios." in html
    assert "Zoonosis" in html
    assert 'href="https://ejemplo.com/vacunas"' in html
    assert "Agendar" not in html


def test_un_evento_se_puede_agendar(client):
    proximo = evento(fecha_evento=timezone.now() + timedelta(days=5))

    html = client.get(url("novedad", proximo)).content.decode()

    assert "Plaza Malvinas" in html
    assert "calendar.google.com" in html
    assert url("agendar", proximo) in html


def test_un_evento_que_paso_no_se_agenda(client):
    html = client.get(
        url("novedad", evento(fecha_evento=timezone.now() - timedelta(days=5)))
    ).content.decode()

    assert "Este evento ya pasó." in html
    assert "calendar.google.com" not in html


def test_descarga_el_archivo_icalendar(client):
    respuesta = client.get(url("agendar", evento()))

    assert respuesta["Content-Type"] == "text/calendar; charset=utf-8"
    assert respuesta["Content-Disposition"].startswith("attachment;")
    assert respuesta.content.decode().startswith("BEGIN:VCALENDAR")


def test_una_novedad_no_tiene_archivo_icalendar(client):
    assert client.get(url("agendar", crear())).status_code == 404


def test_el_menu_enlaza_a_las_novedades_sin_sesion(client):
    assert reverse(LISTA) in client.get(reverse("core:inicio")).content.decode()


# Publicar


def test_una_organizacion_publica(entrar, refugio):
    cliente = entrar(refugio)
    assert reverse(PUBLICAR) in cliente.get(reverse(LISTA)).content.decode()

    respuesta = cliente.post(reverse(PUBLICAR), NOVEDAD, follow=True)

    contenido = ContenidoInformativo.objects.get()
    assert contenido.autor == refugio
    assert respuesta.redirect_chain[0][0] == f"{url('novedad', contenido)}?publicada=1"
    assert "Listo, ya está publicado" in respuesta.content.decode()


def test_con_texto_ofensivo_no_publica(entrar, refugio):
    respuesta = entrar(refugio).post(reverse(PUBLICAR), {**NOVEDAD, "titulo": "Una mierda"})

    assert "Texto ofensivo" in respuesta.content.decode()
    assert not ContenidoInformativo.objects.exists()
    assert not Notificacion.objects.exists()


def test_sin_permiso_no_publica(client, entrar, ana):
    assert reverse("cuentas:login") in client.get(reverse(PUBLICAR)).url
    assert entrar(ana).get(reverse(PUBLICAR)).status_code == 403
    assert entrar(ana).post(reverse(PUBLICAR), NOVEDAD).status_code == 403
    assert not ContenidoInformativo.objects.exists()


# Desde el aviso


def test_el_aviso_lleva_al_contenido_y_queda_leido(entrar, ana, refugio):
    contenido = novedades.publicar(refugio, **NOVEDAD)
    aviso = ana.notificaciones.get()
    cliente = entrar(ana)
    assert "Ver más" in cliente.get(reverse("notificaciones:mis_avisos")).content.decode()

    respuesta = cliente.post(reverse("notificaciones:abrir", args=[aviso.pk]))

    assert respuesta.url == url("novedad", contenido)
    aviso.refresh_from_db()
    assert aviso.leida
