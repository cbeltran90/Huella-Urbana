"""Detectar fichas posiblemente duplicadas y fusionarlas."""

import logging

from constance import config
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.fichas.comparacion import _embeddings
from apps.fichas.fusion import FusionNoPermitida, fusionar_fichas
from apps.fichas.models import FichaAnimal
from apps.fichas.permisos import es_moderador
from apps.imagenes import vision
from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar
from apps.publicaciones.models import Publicacion
from apps.transito.models import Alojamiento, Postulacion

from .models import SugerenciaFusion

logger = logging.getLogger(__name__)

ATRIBUTOS_MINIMOS = 3  # de nombre, tamaño, raza y color (con la misma especie)


class SugerenciaNoResoluble(Exception):
    """No se puede resolver la sugerencia. El mensaje está pensado para mostrarse."""


def _igual(a, b):
    return bool(a) and bool(b) and str(a).strip().lower() == str(b).strip().lower()


def _atributos_en_comun(una, otra):
    pares = [
        (una.nombre, otra.nombre),
        (una.tamano, otra.tamano),
        (una.raza, otra.raza),
        (una.color, otra.color),
    ]
    return sum(_igual(a, b) for a, b in pares)


def _similitud(una, otra):
    propias, ajenas = _embeddings(una), _embeddings(otra)
    if not propias or not ajenas:
        return None
    return max(vision.similitud_coseno(a, b) for a in propias for b in ajenas)


def detectar_duplicados(ficha):
    """Deja en la cola las fichas que se parecen a 'ficha'. Devuelve cuántas sugerencias creó.

    Misma especie y, o bien coinciden al menos ATRIBUTOS_MINIMOS atributos, o bien coincide uno
    y el parecido visual supera UMBRAL_SIMILITUD. Cada par se sugiere una sola vez, aunque ya
    se haya descartado. Si algo falla no se interrumpe lo que estaba haciendo la persona.
    """
    try:
        return _detectar(ficha)
    except Exception:
        logger.exception("No se pudieron buscar fichas duplicadas")
        return 0


def _detectar(ficha):
    if ficha.fusionada_en_id or not ficha.especie:
        return 0
    otras = FichaAnimal.objects.filter(especie=ficha.especie, fusionada_en__isnull=True).exclude(
        pk=ficha.pk
    )
    creadas = 0
    for otra in otras:
        atributos = _atributos_en_comun(ficha, otra)
        if atributos == 0:
            continue
        similitud = _similitud(ficha, otra) if atributos < ATRIBUTOS_MINIMOS else None
        parecidas = similitud is not None and similitud >= config.UMBRAL_SIMILITUD
        if atributos < ATRIBUTOS_MINIMOS and not parecidas:
            continue
        menor, mayor = sorted((ficha, otra), key=lambda f: f.pk)
        _, creada = SugerenciaFusion.objects.get_or_create(
            ficha_a=menor,
            ficha_b=mayor,
            defaults={"atributos": atributos, "similitud": similitud},
        )
        creadas += creada
    return creadas


def tiene_tramite(ficha):
    """Alojamiento abierto o publicación vigente de adopción o tránsito (3B)."""
    tipos = [Publicacion.Tipo.ADOPCION, Publicacion.Tipo.TRANSITO]
    return (
        Alojamiento.objects.filter(ficha=ficha, fecha_fin_real__isnull=True).exists()
        or Publicacion.objects.filter(
            ficha=ficha, tipo__in=tipos, estado=Publicacion.Estado.VIGENTE
        ).exists()
    )


def _verificar(sugerencia, moderador):
    if not es_moderador(moderador):
        raise PermissionError("Solo un moderador o un administrador resuelve sugerencias.")
    if sugerencia.estado != SugerenciaFusion.Estado.PENDIENTE:
        raise SugerenciaNoResoluble("Esta sugerencia ya fue resuelta.")


def _cerrar(sugerencia, moderador, estado, principal=None):
    sugerencia.estado = estado
    sugerencia.principal = principal
    sugerencia.resuelta_por = moderador
    sugerencia.fecha_resolucion = timezone.now()
    sugerencia.save(update_fields=["estado", "principal", "resuelta_por", "fecha_resolucion"])


def descartar(sugerencia, moderador):
    """No son duplicadas: la sugerencia queda descartada y no vuelve a aparecer."""
    with transaction.atomic():
        _verificar(sugerencia, moderador)
        _cerrar(sugerencia, moderador, SugerenciaFusion.Estado.DESCARTADA)


def _postulaciones_de_la_fusionada(principal, sobrante):
    """4A: las pendientes pasan a la principal si está en adopción; si no, se descartan."""
    pendientes = list(
        Postulacion.objects.filter(
            ficha=sobrante, estado=Postulacion.Estado.PENDIENTE
        ).select_related("usuario")
    )
    en_adopcion = principal.estado == FichaAnimal.Estado.EN_ADOPCION
    ya_postulados = set(
        Postulacion.objects.filter(
            ficha=principal, estado__in=[Postulacion.Estado.PENDIENTE, Postulacion.Estado.ELEGIDA]
        ).values_list("usuario_id", flat=True)
    )
    nombre = sobrante.nombre or "La mascota"
    for postulacion in pendientes:
        if en_adopcion and postulacion.usuario_id not in ya_postulados:
            postulacion.ficha = principal
            postulacion.save(update_fields=["ficha"])
            continue
        postulacion.estado = Postulacion.Estado.DESCARTADA
        postulacion.save(update_fields=["estado"])
        notificar(
            postulacion.usuario,
            Notificacion.Tipo.RESULTADO_POSTULACION,
            f"{nombre}: tu postulación se descartó",
            "La ficha estaba duplicada y se unificó con otra. Gracias por tu interés.",
            ficha=principal,
        )


@transaction.atomic
def fusionar(sugerencia, moderador, principal):
    """Fusiona las dos fichas de la sugerencia dejando 'principal'.

    Si las dos tienen un trámite en curso, o lo tiene la que sería la fusionada, no se
    fusiona: el moderador tiene que conservar la que tiene el trámite o resolverlo antes.
    Todo o nada. Lanza SugerenciaNoResoluble con un mensaje para mostrar.
    """
    _verificar(sugerencia, moderador)
    if principal.pk not in (sugerencia.ficha_a_id, sugerencia.ficha_b_id):
        raise SugerenciaNoResoluble("Elegí una de las dos fichas como principal.")
    sobrante = sugerencia.ficha_b if principal.pk == sugerencia.ficha_a_id else sugerencia.ficha_a
    if tiene_tramite(principal) and tiene_tramite(sobrante):
        raise SugerenciaNoResoluble(
            "Las dos fichas tienen un trámite en curso (alojamiento o publicación vigente de "
            "adopción o tránsito). Resolvé uno de los dos antes de fusionar."
        )
    if tiene_tramite(sobrante):
        raise SugerenciaNoResoluble(
            "La otra ficha tiene un trámite en curso: conservala a ella como principal."
        )
    _postulaciones_de_la_fusionada(principal, sobrante)
    try:
        fusionar_fichas(principal, sobrante)
    except FusionNoPermitida as error:
        raise SugerenciaNoResoluble(str(error)) from error
    _cerrar(sugerencia, moderador, SugerenciaFusion.Estado.FUSIONADA, principal)
    # Las demás sugerencias que involucraban a la ficha fusionada ya no tienen sentido.
    pendientes = SugerenciaFusion.objects.filter(estado=SugerenciaFusion.Estado.PENDIENTE)
    for otra in pendientes.filter(Q(ficha_a=sobrante) | Q(ficha_b=sobrante)):
        _cerrar(otra, moderador, SugerenciaFusion.Estado.DESCARTADA)
    return principal
