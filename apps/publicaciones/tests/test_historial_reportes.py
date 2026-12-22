from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import Rol
from apps.moderacion.models import ReporteModeracion
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Estado = ReporteModeracion.Estado
Motivo = ReporteModeracion.Motivo


@pytest.fixture
def moderadora(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com",
        "Moderadora",
        "clave-de-prueba-1",
        estado_cuenta="activa",
        rol=Rol.MODERADOR,
    )


def reporte(publicacion, reportante, motivo, estado=Estado.PENDIENTE, **campos):
    return ReporteModeracion.objects.create(
        publicacion=publicacion, reportante=reportante, motivo=motivo, estado=estado, **campos
    )


def resuelto(publicacion, reportante, motivo, moderadora, horas_atras, estado=Estado.RESUELTO):
    return reporte(
        publicacion,
        reportante,
        motivo,
        estado,
        resuelto_por=moderadora,
        fecha_resolucion=timezone.now() - timedelta(hours=horas_atras),
    )


def listar(cliente, estado):
    respuesta = cliente.get(reverse("panel:reportes"), {"estado": estado})
    return [r.motivo for r in respuesta.context["reportes"]]


def test_los_resueltos_van_del_mas_reciente_al_mas_viejo(entrar, ana, beto, moderadora):
    publicacion = hacer_publicacion(ana, tipo=Publicacion.Tipo.PELIGROSO)
    resuelto(publicacion, beto, Motivo.FALSO, moderadora, horas_atras=5)
    resuelto(publicacion, beto, Motivo.OFENSIVO, moderadora, horas_atras=1)
    resuelto(publicacion, beto, Motivo.FOTO, moderadora, horas_atras=3)

    motivos = listar(entrar(moderadora), Estado.RESUELTO)

    assert motivos == [Motivo.OFENSIVO, Motivo.FOTO, Motivo.FALSO]


def test_los_descartados_tambien_van_por_fecha_de_resolucion(entrar, ana, beto, moderadora):
    publicacion = hacer_publicacion(ana, tipo=Publicacion.Tipo.PELIGROSO)
    resuelto(publicacion, beto, Motivo.FALSO, moderadora, horas_atras=2, estado=Estado.DESCARTADO)
    resuelto(publicacion, beto, Motivo.OTRO, moderadora, horas_atras=1, estado=Estado.DESCARTADO)

    assert listar(entrar(moderadora), Estado.DESCARTADO) == [Motivo.OTRO, Motivo.FALSO]


def test_los_pendientes_siguen_del_mas_viejo_al_mas_nuevo(entrar, ana, beto, moderadora):
    publicacion = hacer_publicacion(ana, tipo=Publicacion.Tipo.PELIGROSO)
    otra = hacer_publicacion(ana, tipo=Publicacion.Tipo.PELIGROSO)
    reporte(publicacion, beto, Motivo.FALSO, fecha=timezone.now() - timedelta(hours=2))
    reporte(otra, beto, Motivo.OFENSIVO, fecha=timezone.now() - timedelta(hours=1))

    assert listar(entrar(moderadora), Estado.PENDIENTE) == [Motivo.FALSO, Motivo.OFENSIVO]


def test_el_listado_dice_quien_lo_resolvio_y_cuando(entrar, ana, beto, moderadora):
    publicacion = hacer_publicacion(ana, tipo=Publicacion.Tipo.PELIGROSO)
    caso = resuelto(publicacion, beto, Motivo.FALSO, moderadora, horas_atras=1)
    cuando = timezone.localtime(caso.fecha_resolucion).strftime("%-d/%-m/%Y %H:%M")

    respuesta = entrar(moderadora).get(reverse("panel:reportes"), {"estado": Estado.RESUELTO})

    assert "Resuelto por Moderadora" in respuesta.content.decode()
    assert cuando in respuesta.content.decode()


def test_los_pendientes_no_muestran_resolucion(entrar, ana, beto, moderadora):
    publicacion = hacer_publicacion(ana, tipo=Publicacion.Tipo.PELIGROSO)
    reporte(publicacion, beto, Motivo.FALSO)

    contenido = entrar(moderadora).get(reverse("panel:reportes")).content.decode()

    assert "Resuelto por" not in contenido
    assert "Descartado por" not in contenido
