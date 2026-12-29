"""Extender el plazo de tránsito: el hogar se queda más tiempo con la mascota."""

from datetime import timedelta

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.cuentas.servicios import esta_suspendido
from apps.fichas.models import FichaAnimal
from apps.fichas.servicios import cambiar_estado
from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar
from apps.publicaciones import servicios as publicaciones

from .models import Postulacion
from .relevo import alojamiento_abierto

MENSAJE_NO_PUEDE = "Solo el hogar de tránsito que tiene a la mascota puede extender el plazo."
MENSAJE_YA_ELEGIDO = "Ya se eligió a otro hogar o a quien la adopta: no se puede extender el plazo."
MENSAJE_SIN_MARGEN = "Ya llegaste a la duración máxima de tu hogar: no se puede extender más."
MENSAJE_FECHA_MAXIMA = "La fecha no puede superar el {:%d/%m/%Y}."
MENSAJE_FECHA_MINIMA = "La nueva fecha tiene que ser posterior al {:%d/%m/%Y}."
MENSAJE_A_POSTULANTES = "El hogar de tránsito extendió el plazo y la mascota sigue con él."

# En adopción: el hogar buscó relevo (o venció el plazo) y la mascota sigue en su casa.
ESTADOS_CON_HOGAR = (FichaAnimal.Estado.EN_TRANSITO, FichaAnimal.Estado.EN_ADOPCION)


class ExtensionNoPermitida(ValueError):
    """No se puede extender el plazo; el mensaje se puede mostrar."""


def puede_extender(usuario, ficha):
    """True si es el hogar que tiene hoy a la mascota (en tránsito o buscando relevo).

    No mira si ya se eligió a alguien: en ese caso la pantalla lo informa (1A).
    """
    if not usuario.is_authenticated or ficha.estado not in ESTADOS_CON_HOGAR:
        return False
    alojamiento = alojamiento_abierto(ficha)
    if alojamiento is None or alojamiento.hogar.usuario_id != usuario.pk:
        return False
    return not esta_suspendido(usuario)


def hay_elegido(ficha):
    """True si ya se eligió a otro hogar o a quien la adopta."""
    return Postulacion.objects.filter(ficha=ficha, estado=Postulacion.Estado.ELEGIDA).exists()


def fechas_permitidas(alojamiento, hoy=None):
    """La primera y la última fecha de fin que se pueden elegir.

    La nueva fecha tiene que ser posterior a la actual (o a hoy, si ya venció) y no puede
    superar la duración máxima del hogar contada desde hoy. Si la mínima queda después de la
    máxima, no hay margen para extender.
    """
    hoy = hoy or timezone.localdate()
    minima = max(alojamiento.fecha_fin_prevista, hoy) + timedelta(days=1)
    maxima = hoy + timedelta(days=alojamiento.hogar.duracion_maxima_dias)
    return minima, maxima


def extender_plazo(ficha, actor, nueva_fecha, hoy=None):
    """El hogar extiende el plazo hasta 'nueva_fecha' y la mascota sigue con él.

    Actualiza la fecha de fin, reinicia el aviso de vencimiento y suma una extensión. Si la
    ficha estaba en adopción, vuelve a "en tránsito" (la publicación de adopción se resuelve
    sola), se publica en tránsito y se descartan las postulaciones de tránsito pendientes,
    avisando a cada postulante; las de adopción siguen. Lanza ExtensionNoPermitida si no
    corresponde; en ese caso no cambia nada.
    Devuelve el alojamiento actualizado.
    """
    with transaction.atomic():
        actual = FichaAnimal.objects.select_for_update().get(pk=ficha.pk)
        alojamiento = alojamiento_abierto(actual)
        if (
            actual.estado not in ESTADOS_CON_HOGAR
            or alojamiento is None
            or alojamiento.hogar.usuario_id != actor.pk
            or esta_suspendido(actor)
        ):
            raise ExtensionNoPermitida(MENSAJE_NO_PUEDE)
        if hay_elegido(actual):
            raise ExtensionNoPermitida(MENSAJE_YA_ELEGIDO)
        minima, maxima = fechas_permitidas(alojamiento, hoy)
        if minima > maxima:
            raise ExtensionNoPermitida(MENSAJE_SIN_MARGEN)
        if nueva_fecha > maxima:
            raise ExtensionNoPermitida(MENSAJE_FECHA_MAXIMA.format(maxima))
        if nueva_fecha < minima:
            raise ExtensionNoPermitida(MENSAJE_FECHA_MINIMA.format(minima - timedelta(days=1)))
        alojamiento.fecha_fin_prevista = nueva_fecha
        alojamiento.aviso_enviado_at = None
        alojamiento.extensiones = F("extensiones") + 1
        alojamiento.save(update_fields=["fecha_fin_prevista", "aviso_enviado_at", "extensiones"])
        if actual.estado == FichaAnimal.Estado.EN_ADOPCION:
            _volver_a_transito(actual, actor)
    ficha.refresh_from_db()
    alojamiento.refresh_from_db()
    return alojamiento


def _volver_a_transito(ficha, actor):
    """Pasos 5 y 6: vuelve a tránsito, se publica así y se cancela la búsqueda de relevo.

    Se descartan solo las postulaciones de tránsito pendientes. Las de adopción siguen, porque
    en tránsito también se puede adoptar (informe 2.4), igual que al ingresar a un hogar.
    """
    descartadas = list(
        Postulacion.objects.filter(
            ficha=ficha, tipo=Postulacion.Tipo.TRANSITO, estado=Postulacion.Estado.PENDIENTE
        ).select_related("usuario")
    )
    Postulacion.objects.filter(pk__in=[p.pk for p in descartadas]).update(
        estado=Postulacion.Estado.DESCARTADA
    )
    cambiar_estado(ficha, FichaAnimal.Estado.EN_TRANSITO, actor=actor)
    publicaciones.publicar_transito_de_ficha(ficha, actor)
    nombre = ficha.nombre or "la mascota"
    for postulacion in descartadas:
        notificar(
            postulacion.usuario,
            Notificacion.Tipo.RESULTADO_POSTULACION,
            f"La búsqueda de {nombre} se canceló",
            MENSAJE_A_POSTULANTES,
            ficha=ficha,
        )
