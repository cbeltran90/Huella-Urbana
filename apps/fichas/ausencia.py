"""Declarar la ausencia de responsable: la ficha pasa a adopción y se publica."""

import logging
from dataclasses import dataclass, field
from datetime import timedelta

from constance import config
from django.db import transaction
from django.utils import timezone

from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar

from .models import FichaAnimal
from .servicios import cambiar_estado


class AusenciaNoAplicable(Exception):
    """La ficha no se puede pasar a adopción sola. El mensaje dice por qué (se puede mostrar)."""


@transaction.atomic
def declarar_ausencia(ficha, actor=None, *, punto=None, contacto=""):
    """La ficha "sin responsable" pasa a "en adopción", queda pública y se publica.

    - Con 'actor' es lo mismo que "solicitar tránsito": le pasa 'punto' y 'contacto'
      y lanza sus mismos errores.
    - Con 'actor=None' la declara el sistema: usa al cuidador como autor y su domicilio
      como ubicación, y le avisa. No hace nada y lanza AusenciaNoAplicable
      si la ficha ya no está sin responsable (así correrlo dos veces no duplica nada), si nadie
      la tiene a cargo o si quien la tiene no registró domicilio.
    Todo ocurre en una transacción: si algo falla, la ficha queda como estaba. Devuelve la ficha.
    """
    from apps.publicaciones import avisos, ubicacion
    from apps.publicaciones import servicios as publicaciones
    from apps.transito import solicitud

    if actor is not None:
        # solicitar_transito ya avisa a las búsquedas.
        solicitud.solicitar_transito(ficha, actor, contacto=contacto, punto=punto)
        return ficha

    actual = FichaAnimal.objects.select_for_update().get(pk=ficha.pk)
    if actual.estado != FichaAnimal.Estado.SIN_RESPONSABLE:
        raise AusenciaNoAplicable("La ficha ya no está sin responsable.")
    cuidador = actual.cuidador
    if cuidador is None:
        raise AusenciaNoAplicable("Nadie la tiene a su cargo: no pasa sola a adopción.")
    if ubicacion.punto_de_domicilio(cuidador) is None:
        raise AusenciaNoAplicable("Quien la tiene a su cargo no tiene domicilio registrado.")
    cambiar_estado(
        actual, FichaAnimal.Estado.EN_ADOPCION, actor=None, cambios={"es_privada": False}
    )
    publicacion = publicaciones.publicar_adopcion_de_ficha(actual, cuidador)
    avisos.avisar_busquedas(actual)
    notificar(
        cuidador,
        Notificacion.Tipo.SISTEMA,
        f"{actual.nombre or 'La mascota'} pasó a adopción",
        "Venció el plazo sin que aparezca su responsable: ya está publicada en adopción.",
        ficha=actual,
        publicacion=publicacion,
    )
    ficha.refresh_from_db()
    return ficha


logger = logging.getLogger(__name__)


@dataclass
class ResultadoAusencias:
    """Qué hizo una corrida de "procesar_ausencias"."""

    declaradas: int = 0
    omitidas: list = field(default_factory=list)  # (id de la ficha, motivo): se reintenta mañana
    fallidas: list = field(default_factory=list)  # ids de fichas que dieron un error inesperado


def fichas_con_plazo_vencido(hoy=None):
    """Las fichas sin responsable, con alguien a cargo, cuyo plazo venció hasta 'hoy'.

    Busca "venció hasta hoy" y no "vence hoy": si la tarea no corrió un día, se pone al día sola.
    """
    hoy = hoy or timezone.localdate()
    limite = hoy - timedelta(days=config.DIAS_AUSENCIA_RESPONSABLE)
    return FichaAnimal.objects.filter(
        estado=FichaAnimal.Estado.SIN_RESPONSABLE,
        cuidador__isnull=False,
        sin_responsable_desde__lte=limite,
    ).order_by("sin_responsable_desde", "pk")


def procesar_ausencias(hoy=None):
    """Pasa a adopción cada ficha con el plazo vencido. Se puede correr más de una vez.

    Cada ficha va en su propia transacción: una que no se puede procesar (por ejemplo, quien la
    tiene a cargo no registró domicilio) queda para la próxima corrida y no frena a las demás.
    """
    resultado = ResultadoAusencias()
    for ficha in list(fichas_con_plazo_vencido(hoy)):
        try:
            declarar_ausencia(ficha)
        except AusenciaNoAplicable as error:
            resultado.omitidas.append((ficha.pk, str(error)))
        except Exception:
            logger.exception("No se pudo pasar a adopción la ficha %s", ficha.pk)
            resultado.fallidas.append(ficha.pk)
        else:
            resultado.declaradas += 1
    return resultado
