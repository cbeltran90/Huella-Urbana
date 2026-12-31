"""Un moderador devuelve a "registrado" una ficha cuyo responsable se presentó."""

from django.db import transaction

from apps.moderacion.auditoria import registrar_accion
from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar
from apps.transito.models import Alojamiento, Postulacion
from apps.transito.puntos import cerrar_alojamiento

from .models import FichaAnimal
from .permisos import es_moderador
from .servicios import cambiar_estado

CONTACTO_MAXIMO = 120  # largo de FichaAnimal.contacto_externo
MENSAJE_NO_PUEDE = "Solo un moderador puede devolver a registrado una ficha en adopción o tránsito."
MENSAJE_FALTA_RESPONSABLE = "Indicá la cuenta del responsable o, si no tiene, su contacto."
MENSAJE_CONTACTO_LARGO = f"El contacto no puede superar los {CONTACTO_MAXIMO} caracteres."
ESTADOS_DEVOLVIBLES = (FichaAnimal.Estado.EN_ADOPCION, FichaAnimal.Estado.EN_TRANSITO)


class DevolucionNoPermitida(ValueError):
    """No se puede devolver la ficha. El mensaje se puede mostrar tal cual."""


def puede_devolver(usuario, ficha):
    return es_moderador(usuario) and ficha.estado in ESTADOS_DEVOLVIBLES


@transaction.atomic
def devolver_a_registrado(ficha, moderador, *, responsable=None, contacto=""):
    """La ficha vuelve a "registrado" con su responsable (una cuenta o, si no tiene, un contacto).

    - Resuelve las publicaciones vigentes de adopción o tránsito (lo hace "cambiar_estado").
    - Descarta las postulaciones pendientes y elegidas, avisando a los postulantes.
    - Si un hogar la alojaba, cierra la estadía como «devuelto al responsable» con
      "cerrar_alojamiento": libera la plaza y no acredita puntos (esta devolución no cuenta como
      tránsito completado). Avisa a quien la tenía a su cargo.
    Lanza DevolucionNoPermitida si no corresponde; en ese caso no cambia nada. Devuelve la ficha.
    """
    actual = FichaAnimal.objects.select_for_update().get(pk=ficha.pk)
    if not puede_devolver(moderador, actual):
        raise DevolucionNoPermitida(MENSAJE_NO_PUEDE)
    contacto = (contacto or "").strip()
    if responsable is None and not contacto:
        raise DevolucionNoPermitida(MENSAJE_FALTA_RESPONSABLE)
    if responsable is None and len(contacto) > CONTACTO_MAXIMO:
        raise DevolucionNoPermitida(MENSAJE_CONTACTO_LARGO)

    activas = [Postulacion.Estado.PENDIENTE, Postulacion.Estado.ELEGIDA]
    postulaciones = list(actual.postulaciones.filter(estado__in=activas).select_related("usuario"))
    avisar = {actual.cuidador} if actual.cuidador_id else set()
    estadia = cerrar_alojamiento(actual, Alojamiento.MotivoFin.DEVUELTO)
    if estadia is not None:
        avisar.add(estadia.hogar.usuario)
    Postulacion.objects.filter(pk__in=[p.pk for p in postulaciones]).update(
        estado=Postulacion.Estado.DESCARTADA
    )
    cambiar_estado(
        actual,
        FichaAnimal.Estado.REGISTRADO,
        actor=moderador,
        cambios={
            "responsable": responsable,
            "contacto_externo": "" if responsable else contacto,
        },
    )

    nombre = actual.nombre or "La mascota"
    for postulacion in postulaciones:
        notificar(
            postulacion.usuario,
            Notificacion.Tipo.RESULTADO_POSTULACION,
            f"{nombre} volvió con su responsable",
            "Su responsable se presentó: ya no está en adopción. Gracias por tu interés.",
            ficha=actual,
        )
    if responsable is not None:
        notificar(
            responsable,
            Notificacion.Tipo.SISTEMA,
            f"{nombre} volvió a tu cuenta",
            "Un moderador la devolvió a tu cuenta como responsable.",
            ficha=actual,
        )
    for usuario in avisar - {responsable}:
        notificar(
            usuario,
            Notificacion.Tipo.SISTEMA,
            f"{nombre} volvió con su responsable",
            "Ya no está a tu cargo: su responsable se presentó.",
            ficha=actual,
        )
    quien = str(responsable) if responsable else f"contacto externo ({contacto})"
    detalle = f"Postulaciones descartadas: {len(postulaciones)}."
    if estadia is not None:
        detalle += " Estadía en un hogar cerrada."
    registrar_accion(moderador, actual, f"Devuelta a «registrado» con {quien}. {detalle}")
    ficha.refresh_from_db()
    return ficha
