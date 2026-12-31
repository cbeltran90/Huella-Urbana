"""Fusión de dos fichas que son el mismo animal (confirmación de coincidencia)."""

from django.apps import apps as django_apps
from django.db import transaction
from django.utils import timezone

from apps.imagenes.models import Fotografia

from .models import FichaAnimal


class FusionNoPermitida(Exception):
    """No se puede fusionar. El mensaje está pensado para mostrarse tal cual a la persona."""


def motivo_de_bloqueo(sobrante):
    """Por qué la ficha sobrante no se puede fusionar todavía; "" si se puede.

    Tiene un trámite en curso (alojamiento abierto, publicación vigente de adopción o tránsito,
    postulaciones activas) o ya fue adoptada: fusionarla dejaría esos trámites colgando.
    """
    from apps.adopcion.servicios import tiene_adopcion_registrada
    from apps.publicaciones.models import Publicacion
    from apps.transito.models import Alojamiento, Postulacion

    en_curso = (
        "Una de las fichas tiene un trámite en curso (%s). Un moderador tiene que resolverlo."
    )
    if Alojamiento.objects.filter(ficha=sobrante, fecha_fin_real__isnull=True).exists():
        return en_curso % "está alojada en un hogar de tránsito"
    tipos = [Publicacion.Tipo.ADOPCION, Publicacion.Tipo.TRANSITO]
    if Publicacion.objects.filter(
        ficha=sobrante, tipo__in=tipos, estado=Publicacion.Estado.VIGENTE
    ).exists():
        return en_curso % "tiene una publicación vigente de adopción o tránsito"
    activas = [Postulacion.Estado.PENDIENTE, Postulacion.Estado.ELEGIDA]
    if Postulacion.objects.filter(ficha=sobrante, estado__in=activas).exists():
        return en_curso % "tiene postulaciones sin resolver"
    if tiene_adopcion_registrada(sobrante):
        return "Una de las fichas ya fue adoptada y no se puede fusionar."
    return ""


@transaction.atomic
def fusionar_fichas(principal, sobrante):
    """Pasa lo de 'sobrante' a 'principal' y deja a 'sobrante' solo como rastro.

    Pasan las fotos, las publicaciones, las notificaciones y los hitos sanitarios; si la
    principal no tiene quien la tenga a cargo, hereda al de la sobrante. Si las dos tienen un
    hito del mismo tipo se queda el de la principal (la base no admite dos por tipo). Lanza
    FusionNoPermitida si la sobrante tiene un trámite en curso. Devuelve la principal.
    """
    from apps.notificaciones.models import Notificacion
    from apps.publicaciones.models import Publicacion
    from apps.transito.models import Alojamiento, HitoSanitario

    if sobrante.pk == principal.pk:
        return principal
    if sobrante.fusionada_en_id or principal.fusionada_en_id:
        raise FusionNoPermitida("Una de las fichas ya fue fusionada con otra.")
    motivo = motivo_de_bloqueo(sobrante)
    if motivo:
        raise FusionNoPermitida(motivo)

    Fotografia.objects.filter(ficha=sobrante).update(ficha=principal)
    Publicacion.objects.filter(ficha=sobrante).update(ficha=principal)
    Notificacion.objects.filter(ficha=sobrante).update(ficha=principal)
    _mover_favoritos(principal, sobrante)
    # Los hitos pasan, salvo los de un tipo que la principal ya tiene (queda el suyo y el repetido
    # se queda con la sobrante como rastro). Las estadías cerradas pasan con sus hitos, para que
    # hito y estadía apunten a la misma ficha; una estadía con un hito repetido se queda.
    tipos_de_la_principal = list(
        HitoSanitario.objects.filter(ficha=principal).values_list("tipo", flat=True)
    )
    repetidos = HitoSanitario.objects.filter(ficha=sobrante, tipo__in=tipos_de_la_principal)
    estadias_con_repetidos = list(repetidos.values_list("alojamiento_id", flat=True))
    HitoSanitario.objects.filter(ficha=sobrante).exclude(tipo__in=tipos_de_la_principal).update(
        ficha=principal
    )
    Alojamiento.objects.filter(ficha=sobrante, fecha_fin_real__isnull=False).exclude(
        pk__in=estadias_con_repetidos
    ).update(ficha=principal)
    if sobrante.cuidador_id and not principal.cuidador_id:
        principal.cuidador = sobrante.cuidador
        campos = ["cuidador"]
        # Sin responsable, el plazo de ausencia corre desde que alguien la tiene: pasa la fecha.
        if (
            principal.estado == FichaAnimal.Estado.SIN_RESPONSABLE
            and principal.sin_responsable_desde is None
        ):
            principal.sin_responsable_desde = sobrante.sin_responsable_desde or timezone.localdate()
            campos.append("sin_responsable_desde")
        principal.save(update_fields=campos)
    # La sobrante queda solo como rastro: sin cuidador ni plazo de "sin responsable".
    sobrante.fusionada_en = principal
    sobrante.cuidador = None
    sobrante.cuidador_contacto = ""
    sobrante.sin_responsable_desde = None
    sobrante.save(
        update_fields=["fusionada_en", "cuidador", "cuidador_contacto", "sin_responsable_desde"]
    )
    return principal


def _modelo_de_favoritos():
    """El modelo `Favorito`, o None mientras no exista."""
    for modelo in django_apps.get_models():
        if modelo.__name__ == "Favorito":
            return modelo
    return None


def _mover_favoritos(principal, sobrante):
    """Los favoritos de la sobrante pasan a la principal, sin repetir a quien ya la tenía."""
    modelo = _modelo_de_favoritos()
    if modelo is None:
        return
    campos = {campo.name for campo in modelo._meta.get_fields()}
    if "ficha" not in campos:
        return
    favoritos = modelo.objects.filter(ficha=sobrante)
    if "usuario" in campos:
        ya_la_tienen = list(
            modelo.objects.filter(ficha=principal).values_list("usuario_id", flat=True)
        )
        favoritos.filter(usuario_id__in=ya_la_tienen).delete()
    favoritos.update(ficha=principal)
