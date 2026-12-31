"""Ofrecer en adopción un animal registrado y retirarlo de adopción."""

from django.db import transaction

from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar
from apps.transito.models import Alojamiento, Postulacion

from .models import FichaAnimal
from .permisos import es_responsable, tiene_adopcion_registrada
from .servicios import cambiar_estado

MENSAJE_NO_PUEDE_OFRECER = (
    "Solo el responsable puede ofrecer en adopción una mascota registrada que no fue adoptada."
)
MENSAJE_FALTA_UBICACION = "Indicá tu ubicación en el mapa o con el GPS."
MENSAJE_NO_PUEDE_RETIRAR = "Solo quien ofreció la mascota puede retirarla de adopción."
MENSAJE_EN_UN_HOGAR = "No se puede retirar: la mascota ya está en un hogar de tránsito."
MENSAJE_YA_ELEGIDO = "No se puede retirar: ya se eligió a una persona."
MENSAJE_A_LOS_POSTULANTES = "Quien la ofrecía la retiró de adopción. Gracias por tu interés."
MENSAJE_CON_EXTRAVIO = (
    "Esta mascota tiene un extravío abierto: cerralo antes de ofrecerla en adopción."
)
MENSAJE_EXTRAVIO_EN_ADOPCION = (
    "Esa mascota está en adopción: cancelá la adopción antes de publicar su extravío."
)
MENSAJE_YA_TIENE_EXTRAVIO = "Esta mascota ya tiene un extravío publicado."
MENSAJE_SIN_FOTO = "Para ofrecerla en adopción, subí al menos una foto de la mascota."
# En adopción o en un hogar de tránsito: la mascota está en el circuito de adopción.
ESTADOS_EN_ADOPCION = (FichaAnimal.Estado.EN_ADOPCION, FichaAnimal.Estado.EN_TRANSITO)


class OfertaNoPermitida(ValueError):
    """No se puede ofrecer ni retirar; el mensaje se puede mostrar tal cual."""


def puede_ofrecer(usuario, ficha):
    """El responsable de una ficha registrada que no tiene una adopción registrada."""
    return (
        es_responsable(usuario, ficha)
        and ficha.estado == FichaAnimal.Estado.REGISTRADO
        and not tiene_adopcion_registrada(ficha)
    )


def esta_en_adopcion(ficha):
    """La ficha está en adopción o en un hogar de tránsito."""
    return ficha.estado in ESTADOS_EN_ADOPCION


def tiene_extravio_abierto(ficha):
    """La ficha tiene una publicación de extravío vigente."""
    from apps.publicaciones.models import Publicacion

    return ficha.publicaciones.filter(
        tipo=Publicacion.Tipo.EXTRAVIO, estado=Publicacion.Estado.VIGENTE
    ).exists()


def motivo_para_no_retirar(usuario, ficha):
    """Por qué no puede retirarla de adopción; "" si puede."""
    if not es_responsable(usuario, ficha) or ficha.estado != FichaAnimal.Estado.EN_ADOPCION:
        return MENSAJE_NO_PUEDE_RETIRAR
    if Alojamiento.objects.filter(ficha=ficha, fecha_fin_real__isnull=True).exists():
        return MENSAJE_EN_UN_HOGAR
    if ficha.postulaciones.filter(estado=Postulacion.Estado.ELEGIDA).exists():
        return MENSAJE_YA_ELEGIDO
    return ""


def puede_retirar(usuario, ficha):
    return not motivo_para_no_retirar(usuario, ficha)


@transaction.atomic
def ofrecer_en_adopcion(ficha, actor, *, punto=None, descripcion="", telefono_visible=""):
    """La ficha pasa a "en adopción" a cargo de su responsable y se publica.

    La ficha queda pública. 'punto' solo hace falta si el responsable no tiene domicilio.
    Con un extravío abierto no se puede: primero hay que cerrarlo. Tampoco sin fotos.
    Lanza OfertaNoPermitida si no puede o falta la ubicación, y
    DomicilioInvalido (de cuentas) si el punto está fuera de la zona; no queda nada a medias.
    """
    from apps.publicaciones import avisos, ubicacion
    from apps.publicaciones import servicios as publicaciones

    actual = FichaAnimal.objects.select_for_update().get(pk=ficha.pk)
    if not puede_ofrecer(actor, actual):
        raise OfertaNoPermitida(MENSAJE_NO_PUEDE_OFRECER)
    if tiene_extravio_abierto(actual):
        raise OfertaNoPermitida(MENSAJE_CON_EXTRAVIO)
    if not actual.fotografias.exists():
        raise OfertaNoPermitida(MENSAJE_SIN_FOTO)
    if punto is None and ubicacion.punto_de_domicilio(actor) is None:
        raise OfertaNoPermitida(MENSAJE_FALTA_UBICACION)
    cambiar_estado(
        actual,
        FichaAnimal.Estado.EN_ADOPCION,
        actor=actor,
        cambios={"cuidador": actor, "es_privada": False},
    )
    publicacion = publicaciones.publicar_adopcion_de_ficha(
        actual, actor, punto=punto, descripcion=descripcion, telefono_visible=telefono_visible
    )
    avisos.avisar_busquedas(actual)
    ficha.refresh_from_db()
    return publicacion


@transaction.atomic
def retirar_de_adopcion(ficha, actor):
    """La ficha vuelve a "registrado", su publicación se resuelve y las postulaciones
    pendientes se descartan avisando a los postulantes. Devuelve cuántas se descartaron.
    Lanza OfertaNoPermitida (con el motivo) si no se puede; no cambia nada.
    """
    actual = FichaAnimal.objects.select_for_update().get(pk=ficha.pk)
    motivo = motivo_para_no_retirar(actor, actual)
    if motivo:
        raise OfertaNoPermitida(motivo)
    pendientes = list(
        actual.postulaciones.filter(estado=Postulacion.Estado.PENDIENTE).select_related("usuario")
    )
    Postulacion.objects.filter(pk__in=[p.pk for p in pendientes]).update(
        estado=Postulacion.Estado.DESCARTADA
    )
    cambiar_estado(actual, FichaAnimal.Estado.REGISTRADO, actor=actor)
    nombre = actual.nombre or "La mascota"
    for postulacion in pendientes:
        notificar(
            postulacion.usuario,
            Notificacion.Tipo.RESULTADO_POSTULACION,
            f"{nombre} ya no está en adopción",
            MENSAJE_A_LOS_POSTULANTES,
            ficha=actual,
        )
    ficha.refresh_from_db()
    return len(pendientes)


MENSAJE_PUBLICACION_ELIMINADA = (
    "La publicación de esta mascota fue eliminada por moderación. Gracias por tu interés."
)


@transaction.atomic
def al_eliminar_la_publicacion(ficha, moderador):
    """Un moderador eliminó la publicación de adopción o de tránsito de la ficha.

    Se descartan las postulaciones pendientes, avisando a cada postulante, salvo en tránsito:
    ahí la mascota sigue adoptable y solo se va la publicación. La ficha vuelve a
    "registrado" solo en el caso simple: tiene responsable, no hay una estadía abierta en un
    hogar y no hay una postulación elegida. En los demás casos no cambia de estado: decide
    después quien la tiene a cargo o un moderador (devolución o retiro de adopción).
    Devuelve None si la ficha ya no estaba en adopción ni en tránsito; si no,
    (descartadas, volvio_a_registrado).
    """
    actual = FichaAnimal.objects.select_for_update().get(pk=ficha.pk)
    if actual.estado not in ESTADOS_EN_ADOPCION:
        return None
    # En un hogar de tránsito se puede adoptar: esas postulaciones siguen vivas.
    en_transito = actual.estado == FichaAnimal.Estado.EN_TRANSITO
    pendientes = []
    if not en_transito:
        pendientes = list(
            actual.postulaciones.filter(estado=Postulacion.Estado.PENDIENTE).select_related(
                "usuario"
            )
        )
    Postulacion.objects.filter(pk__in=[p.pk for p in pendientes]).update(
        estado=Postulacion.Estado.DESCARTADA
    )
    estadia_abierta = Alojamiento.objects.filter(ficha=actual, fecha_fin_real__isnull=True).exists()
    hay_elegida = actual.postulaciones.filter(estado=Postulacion.Estado.ELEGIDA).exists()
    # Solo vuelve una ficha en adopción: la que está en un hogar sigue su camino con el hogar.
    vuelve = (
        actual.estado == FichaAnimal.Estado.EN_ADOPCION
        and actual.responsable_id is not None
        and not estadia_abierta
        and not hay_elegida
    )
    if vuelve:
        cambiar_estado(actual, FichaAnimal.Estado.REGISTRADO, actor=moderador)
    nombre = actual.nombre or "La mascota"
    for postulacion in pendientes:
        notificar(
            postulacion.usuario,
            Notificacion.Tipo.RESULTADO_POSTULACION,
            f"{nombre} ya no está en adopción",
            MENSAJE_PUBLICACION_ELIMINADA,
            ficha=actual,
        )
    ficha.refresh_from_db()
    return len(pendientes), vuelve
