import pytest
from django.conf import settings
from django.shortcuts import resolve_url
from django.urls import reverse

from apps.core import filtros
from apps.cuentas.models import Rol
from apps.moderacion import reportes
from apps.moderacion.models import ReporteModeracion
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Motivo = ReporteModeracion.Motivo


def url(publicacion):
    return reverse("moderacion:reportar", args=[publicacion.pk])


def publicacion_de(autor, **campos):
    return hacer_publicacion(autor, tipo=Publicacion.Tipo.EXTRAVIO, **campos)


def test_el_reporte_queda_pendiente_en_la_cola(entrar, ana, beto):
    publicacion = publicacion_de(ana)

    respuesta = entrar(beto).post(
        url(publicacion), {"motivo": Motivo.FALSO, "comentario": "El teléfono no existe"}
    )

    reporte = ReporteModeracion.objects.get()
    assert respuesta.status_code == 200
    assert "Reporte enviado" in respuesta.content.decode()
    assert reporte.publicacion == publicacion
    assert reporte.reportante == beto
    assert reporte.motivo == Motivo.FALSO
    assert reporte.comentario == "El teléfono no existe"
    assert reporte.estado == ReporteModeracion.Estado.PENDIENTE
    assert reporte.resuelto_por is None


def test_la_pantalla_lista_los_motivos(entrar, ana, beto):
    contenido = entrar(beto).get(url(publicacion_de(ana))).content.decode()

    for motivo in ("Contenido ofensivo", "Foto que no corresponde", "Datos falsos"):
        assert motivo in contenido
    assert "Publicación repetida" in contenido
    assert "Otro" in contenido


def test_el_texto_ofensivo_se_rechaza(entrar, ana, beto, monkeypatch):
    monkeypatch.setattr(filtros, "contiene_ofensivo", lambda texto: True)
    publicacion = publicacion_de(ana)

    respuesta = entrar(beto).post(url(publicacion), {"motivo": Motivo.OFENSIVO, "comentario": "x"})

    assert respuesta.status_code == 200
    assert "Texto ofensivo" in respuesta.content.decode()
    assert not ReporteModeracion.objects.exists()


def test_sin_motivo_no_se_envia(entrar, ana, beto):
    respuesta = entrar(beto).post(url(publicacion_de(ana)), {"comentario": "algo"})

    assert respuesta.status_code == 200
    assert not ReporteModeracion.objects.exists()


def test_el_motivo_otro_pide_un_comentario(entrar, ana, beto):
    respuesta = entrar(beto).post(url(publicacion_de(ana)), {"motivo": Motivo.OTRO})

    assert respuesta.status_code == 200
    assert "Contanos brevemente el motivo" in respuesta.content.decode()
    assert not ReporteModeracion.objects.exists()


def test_quien_no_inicio_sesion_va_al_ingreso(client, ana):
    respuesta = client.post(url(publicacion_de(ana)), {"motivo": Motivo.FALSO})

    assert respuesta.status_code == 302
    assert respuesta.url.startswith(resolve_url(settings.LOGIN_URL))
    assert not ReporteModeracion.objects.exists()


def test_no_se_abren_dos_reportes_pendientes_de_la_misma_persona(ana, beto):
    publicacion = publicacion_de(ana)

    primero = reportes.reportar(beto, publicacion, Motivo.FALSO)
    segundo = reportes.reportar(beto, publicacion, Motivo.OFENSIVO)

    assert primero == segundo
    assert ReporteModeracion.objects.count() == 1


def test_dos_personas_pueden_reportar_la_misma_publicacion(ana, beto, django_user_model):
    otra = django_user_model.objects.create_user(
        "otra@ejemplo.com", "Otra", "clave-de-prueba-1", estado_cuenta="activa"
    )
    publicacion = publicacion_de(ana)

    reportes.reportar(beto, publicacion, Motivo.FALSO)
    reportes.reportar(otra, publicacion, Motivo.FALSO)

    assert ReporteModeracion.objects.count() == 2


def test_una_publicacion_eliminada_no_se_puede_reportar(entrar, ana, beto):
    eliminada = publicacion_de(ana, estado=Publicacion.Estado.ELIMINADA)

    assert entrar(beto).get(url(eliminada)).status_code == 404


def test_un_silvestre_ajeno_no_se_puede_reportar(entrar, ana, beto):
    silvestre = hacer_publicacion(ana, tipo=Publicacion.Tipo.SILVESTRE)

    assert entrar(beto).get(url(silvestre)).status_code == 404
    assert entrar(ana).get(url(silvestre)).status_code == 200


def test_el_detalle_ofrece_reportar_a_los_demas_pero_no_al_autor(entrar, ana, beto):
    publicacion = publicacion_de(ana)
    detalle = reverse("publicaciones:detalle", args=[publicacion.pk])

    assert url(publicacion) in entrar(beto).get(detalle).content.decode()
    assert url(publicacion) not in entrar(ana).get(detalle).content.decode()


def test_el_administrador_ve_los_reportes_en_el_admin(client, ana, beto, django_user_model):
    reportes.reportar(beto, publicacion_de(ana), Motivo.FALSO)
    administrador = django_user_model.objects.create_user(
        "admin@ejemplo.com",
        "Administradora",
        "clave-de-prueba-1",
        estado_cuenta="activa",
        rol=Rol.ADMINISTRADOR,
    )
    client.force_login(administrador)

    respuesta = client.get(reverse("admin:moderacion_reportemoderacion_changelist"))

    assert respuesta.status_code == 200
