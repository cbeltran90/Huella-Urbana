from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import Rol, Sancion
from apps.mapa import capas
from apps.moderacion import reportes
from apps.moderacion.models import ReporteModeracion
from apps.notificaciones.models import Notificacion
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


@pytest.fixture
def reporte(ana, beto):
    publicacion = hacer_publicacion(ana, tipo=Publicacion.Tipo.PELIGROSO)
    return reportes.reportar(beto, publicacion, Motivo.FALSO)


def resolver(cliente, reporte, **datos):
    return cliente.post(reverse("moderacion:reporte", args=[reporte.pk]), datos)


def test_la_cola_es_solo_de_moderadores_y_lista_los_pendientes(entrar, reporte, ana, moderadora):
    url = reverse("moderacion:cola")

    assert entrar(ana).get(url).status_code == 404
    respuesta = entrar(moderadora).get(url)
    assert respuesta.status_code == 200
    assert "Datos falsos" in respuesta.content.decode()


def test_la_cola_filtra_por_estado(entrar, reporte, moderadora):
    cliente = entrar(moderadora)
    resolver(cliente, reporte, descartar="1")

    pendientes = cliente.get(reverse("moderacion:cola")).content.decode()
    descartados = cliente.get(reverse("moderacion:cola") + "?estado=descartado").content.decode()

    assert "Datos falsos" not in pendientes
    assert "Datos falsos" in descartados


def test_un_usuario_comun_no_resuelve(entrar, reporte, beto):
    respuesta = resolver(entrar(beto), reporte, eliminar="on", motivo="x")

    reporte.refresh_from_db()
    assert respuesta.status_code == 404
    assert reporte.estado == Estado.PENDIENTE


def test_descartar_deja_el_reporte_descartado_y_la_publicacion_intacta(entrar, reporte, moderadora):
    resolver(entrar(moderadora), reporte, descartar="1", motivo="No corresponde")

    reporte.refresh_from_db()
    assert reporte.estado == Estado.DESCARTADO
    assert reporte.resuelto_por == moderadora
    assert reporte.fecha_resolucion is not None
    assert reporte.publicacion.estado == Publicacion.Estado.VIGENTE


def test_eliminar_saca_la_publicacion_del_mapa_y_avisa_al_autor(entrar, reporte, ana, moderadora):
    resolver(entrar(moderadora), reporte, eliminar="on", motivo="Datos falsos comprobados")

    reporte.refresh_from_db()
    publicacion = reporte.publicacion
    assert reporte.estado == Estado.RESUELTO
    assert publicacion.estado == Publicacion.Estado.ELIMINADA
    assert publicacion.fecha_eliminacion is not None
    assert capas.geojson()["features"] == []
    aviso = Notificacion.objects.get(usuario=ana)
    assert aviso.tipo == Notificacion.Tipo.SISTEMA
    assert "Datos falsos comprobados" in aviso.mensaje


def test_eliminar_resuelve_tambien_los_otros_reportes_de_esa_publicacion(
    entrar, reporte, moderadora, django_user_model
):
    otra = django_user_model.objects.create_user(
        "otra@ejemplo.com", "Otra", "clave-de-prueba-1", estado_cuenta="activa"
    )
    segundo = reportes.reportar(otra, reporte.publicacion, Motivo.OFENSIVO)

    resolver(entrar(moderadora), reporte, eliminar="on", motivo="Ofensiva")

    segundo.refresh_from_db()
    assert segundo.estado == Estado.RESUELTO


def test_la_primera_suspension_es_temporal_y_queda_ligada_al_reporte(
    entrar, reporte, ana, moderadora
):
    resolver(entrar(moderadora), reporte, medida="suspension", motivo="Datos falsos")

    reporte.refresh_from_db()
    sancion = Sancion.objects.get(usuario=ana)
    assert sancion.tipo == Sancion.Tipo.TEMPORAL
    assert sancion.aplicada_por == moderadora
    assert reporte.sancion == sancion
    assert reporte.estado == Estado.RESUELTO
    assert reporte.publicacion.estado == Publicacion.Estado.VIGENTE  # solo sancionó


def test_despues_de_una_suspension_la_siguiente_es_permanente(entrar, reporte, ana, moderadora):
    ahora = timezone.now()
    Sancion.objects.create(
        usuario=ana,
        email_hash=ana.email_hash,
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Antes",
        inicio=ahora - timedelta(days=30),
        fin=ahora - timedelta(days=23),
    )

    resolver(entrar(moderadora), reporte, medida="suspension", motivo="Reincidente")

    assert Sancion.objects.filter(usuario=ana, tipo=Sancion.Tipo.PERMANENTE).exists()


def test_el_moderador_puede_elegir_la_suspension_permanente(entrar, reporte, ana, moderadora):
    resolver(entrar(moderadora), reporte, medida="permanente", motivo="Grave")

    assert Sancion.objects.get(usuario=ana).tipo == Sancion.Tipo.PERMANENTE


def test_la_advertencia_avisa_y_no_cuenta_para_la_escalada(entrar, reporte, ana, moderadora):
    resolver(entrar(moderadora), reporte, medida="advertencia", motivo="Cuidá los datos")

    reporte.refresh_from_db()
    assert not Sancion.objects.exists()
    assert reporte.estado == Estado.RESUELTO
    assert "Cuidá los datos" in Notificacion.objects.get(usuario=ana).mensaje


def test_se_puede_eliminar_y_sancionar_a_la_vez(entrar, reporte, ana, moderadora):
    resolver(entrar(moderadora), reporte, eliminar="on", medida="suspension", motivo="Ofensiva")

    reporte.refresh_from_db()
    assert reporte.publicacion.estado == Publicacion.Estado.ELIMINADA
    assert reporte.sancion is not None


def test_sin_accion_hay_que_descartar(entrar, reporte, moderadora):
    respuesta = resolver(entrar(moderadora), reporte, motivo="nada")

    reporte.refresh_from_db()
    assert respuesta.status_code == 200
    assert "Elegí al menos una acción" in respuesta.content.decode()
    assert reporte.estado == Estado.PENDIENTE


def test_una_medida_pide_el_motivo(entrar, reporte, moderadora):
    respuesta = resolver(entrar(moderadora), reporte, medida="advertencia")

    assert "Indicá el motivo" in respuesta.content.decode()
    assert not Sancion.objects.exists()


def test_si_no_se_puede_sancionar_la_publicacion_tampoco_se_elimina(entrar, beto, moderadora):
    propia = hacer_publicacion(moderadora, tipo=Publicacion.Tipo.PELIGROSO)
    reporte = reportes.reportar(beto, propia, Motivo.FALSO)

    respuesta = resolver(
        entrar(moderadora), reporte, eliminar="on", medida="suspension", motivo="Prueba"
    )

    propia.refresh_from_db()
    reporte.refresh_from_db()
    assert "No podés sancionar tu propia cuenta" in respuesta.content.decode()
    assert propia.estado == Publicacion.Estado.VIGENTE  # no quedó a medias
    assert reporte.estado == Estado.PENDIENTE


def test_un_reporte_resuelto_no_se_resuelve_dos_veces(entrar, reporte, moderadora):
    cliente = entrar(moderadora)
    resolver(cliente, reporte, descartar="1")

    respuesta = resolver(cliente, reporte, eliminar="on", motivo="tarde")

    reporte.refresh_from_db()
    assert "ya fue resuelto" in respuesta.content.decode()
    assert reporte.estado == Estado.DESCARTADO
    assert reporte.publicacion.estado == Publicacion.Estado.VIGENTE
