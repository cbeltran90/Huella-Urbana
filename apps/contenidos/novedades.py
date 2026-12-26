"""Publicar y consultar novedades, eventos (CU-36) y alertas sanitarias (CU-37)."""

from django.db import transaction
from django.utils import timezone

from apps.cuentas.moderacion import puede_moderar
from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar_a_todos

from .models import ContenidoInformativo

POR_PAGINA = 20
MENSAJE_NO_PUEDE = "Solo una organización, un moderador o un administrador puede publicar."

Tipo = ContenidoInformativo.Tipo
TIPO_DE_AVISO = {
    Tipo.NOVEDAD: Notificacion.Tipo.NOVEDAD,
    Tipo.EVENTO: Notificacion.Tipo.EVENTO,
    Tipo.ALERTA: Notificacion.Tipo.ALERTA_SANITARIA,
}


class PublicacionNoPermitida(ValueError):
    """La persona no puede publicar contenidos; el mensaje se puede mostrar."""


def puede_publicar(usuario):
    """Las organizaciones (también Zoonosis), los moderadores y los administradores."""
    return puede_moderar(usuario) or (
        usuario.is_authenticated and (usuario.es_organizacion or usuario.es_zoonosis)
    )


def _mensaje(contenido):
    if contenido.tipo == Tipo.EVENTO:
        cuando = timezone.localtime(contenido.fecha_evento)
        return f"{cuando:%d/%m/%Y} a las {cuando:%H:%M} en {contenido.lugar_evento}"
    if contenido.tipo == Tipo.ALERTA:
        hasta = f"{contenido.vigencia_hasta:%d/%m/%Y}"
        return f"Alerta de {contenido.organismo_emisor}, vigente hasta el {hasta}"
    return f"Novedad de {contenido.organismo_emisor}"


@transaction.atomic
def publicar(usuario, **datos):
    """Publica el contenido y lo suma al centro de avisos de todas las cuentas activas.

    El push lo envía después el cron, a quienes no desactivaron ese tipo de aviso (las
    alertas sanitarias no se pueden desactivar).
    """
    if not puede_publicar(usuario):
        raise PublicacionNoPermitida(MENSAJE_NO_PUEDE)
    contenido = ContenidoInformativo.objects.create(autor=usuario, **datos)
    notificar_a_todos(
        TIPO_DE_AVISO[contenido.tipo], contenido.titulo, _mensaje(contenido), contenido=contenido
    )
    return contenido


def emitir_alerta(usuario, **datos):
    """Publica una alerta sanitaria: queda fijada en el encabezado hasta el fin de su vigencia."""
    categoria = ContenidoInformativo.Categoria.SALUD
    return publicar(usuario, tipo=Tipo.ALERTA, categoria=categoria, **datos)


def alertas_vigentes():
    """Las alertas para fijar en el encabezado; el último día de vigencia está incluido."""
    return ContenidoInformativo.objects.filter(
        tipo=Tipo.ALERTA, vigencia_hasta__gte=timezone.localdate()
    )


def listado(categoria=""):
    """Novedades y eventos, de lo último publicado a lo primero."""
    contenidos = ContenidoInformativo.objects.exclude(tipo=Tipo.ALERTA)
    if categoria in ContenidoInformativo.Categoria.values:
        contenidos = contenidos.filter(categoria=categoria)
    return contenidos
