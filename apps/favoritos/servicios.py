"""Marcar fichas como favoritas y avisar cuando cambian de estado (CU-22)."""

from apps.fichas.models import FichaAnimal
from apps.fichas.permisos import es_cuidador, es_responsable, puede_ver
from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar

from .models import Favorito

Estado = FichaAnimal.Estado
ESTADOS_DISPONIBLES = (Estado.EN_ADOPCION, Estado.EN_TRANSITO)

MENSAJE_NO_PUEDE = "Solo podés marcar mascotas que están en adopción o en tránsito."
MENSAJE_AVISO = "La tenés entre tus favoritas."
# Una ficha nunca vuelve a "sin responsable", así que ese estado no tiene título.
TITULOS = {
    Estado.EN_ADOPCION: "{nombre} está en adopción",
    Estado.EN_TRANSITO: "{nombre} está en un hogar de tránsito",
    Estado.REGISTRADO: "{nombre} ya no está en adopción",
}


class FavoritoNoPermitido(ValueError):
    """No se puede marcar la ficha; el mensaje se puede mostrar."""


def puede_marcar(usuario, ficha):
    """Una ficha disponible que la persona puede ver y no tiene a su nombre ni a su cargo."""
    return (
        usuario.is_authenticated
        and ficha.estado in ESTADOS_DISPONIBLES
        and puede_ver(usuario, ficha)
        and not es_responsable(usuario, ficha)
        and not es_cuidador(usuario, ficha)
    )


def es_favorita(usuario, ficha):
    return (
        usuario.is_authenticated and Favorito.objects.filter(usuario=usuario, ficha=ficha).exists()
    )


def marcar(usuario, ficha):
    """Agrega la ficha a los favoritos. Si ya estaba, no cambia nada. Devuelve el Favorito."""
    if not puede_marcar(usuario, ficha):
        raise FavoritoNoPermitido(MENSAJE_NO_PUEDE)
    favorito, _ = Favorito.objects.get_or_create(usuario=usuario, ficha=ficha)
    return favorito


def desmarcar(usuario, ficha):
    """Quita la ficha de los favoritos, en cualquier estado: dejan de llegar sus avisos (1A)."""
    Favorito.objects.filter(usuario=usuario, ficha=ficha).delete()


def avisar_cambio_de_estado(ficha, actor=None):
    """Avisa a quienes la tienen de favorita que la ficha cambió de estado.

    No se avisa a quien hizo el cambio ni a quien pasó a tener la mascota: ya lo saben. El aviso
    no dice con quién está.
    """
    enterados = [actor.pk if actor else None, ficha.responsable_id, ficha.cuidador_id]
    favoritos = ficha.favoritos.exclude(usuario__in=[pk for pk in enterados if pk])
    titulo = TITULOS[ficha.estado].format(nombre=ficha.nombre or "Una mascota")
    for favorito in favoritos.select_related("usuario"):
        notificar(favorito.usuario, Notificacion.Tipo.FAVORITO, titulo, MENSAJE_AVISO, ficha=ficha)
