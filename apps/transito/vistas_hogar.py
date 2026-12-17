"""Perfil de un hogar de tránsito postulado, visto por quien elige."""

from django.http import Http404
from django.shortcuts import get_object_or_404, render

from apps.cuentas.decoradores import cuenta_habilitada
from apps.fichas.models import FichaAnimal

from . import eleccion, niveles
from .models import PerfilTransito, Postulacion
from .servicios import esta_disponible


def _disponibilidad(perfil):
    """Texto de la disponibilidad del hogar hoy."""
    if esta_disponible(perfil):
        return "Disponible"
    if perfil.activo and perfil.pausa_hasta:
        return f"En pausa hasta el {perfil.pausa_hasta:%d/%m/%Y}"
    return "No disponible"


def _especies(perfil):
    """Las especies que acepta, con su nombre para mostrar."""
    nombres = dict(FichaAnimal.Especie.choices)
    return [nombres.get(especie, especie) for especie in perfil.especies]


@cuenta_habilitada
def perfil_hogar(request, postulacion_pk):
    """Nivel, puntaje, preferencias y disponibilidad del hogar; sin datos del hogar ni contacto.

    Solo para quien puede elegir hogar para esa ficha y solo con la postulación de tránsito
    pendiente. En cualquier otro caso responde 404, para no revelar que existe.
    """
    postulacion = get_object_or_404(
        Postulacion.objects.select_related("ficha", "usuario"),
        pk=postulacion_pk,
        tipo=Postulacion.Tipo.TRANSITO,
        estado=Postulacion.Estado.PENDIENTE,
    )
    if not eleccion.puede_elegir(request.user, postulacion.ficha):
        raise Http404
    perfil = get_object_or_404(PerfilTransito, usuario=postulacion.usuario)
    puntaje = niveles.puntaje(perfil)
    contexto = {
        "ficha": postulacion.ficha,
        "nombre": postulacion.usuario.nombre_usuario,
        "nivel": niveles.nivel(puntaje),
        "puntaje": puntaje,
        "especies": _especies(perfil),
        "tamano_maximo": perfil.get_tamano_maximo_display(),
        "disponibilidad": _disponibilidad(perfil),
    }
    return render(request, "transito/perfil_hogar.html", contexto)
