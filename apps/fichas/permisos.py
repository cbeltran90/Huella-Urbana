"""Quién puede ver, editar y dar de baja una ficha."""

from apps.cuentas.models import Sancion
from apps.cuentas.moderacion import puede_moderar

from .models import FichaAnimal


def es_moderador(usuario):
    """Moderadores y administradores: la regla única de cuentas (informe, sección 4)."""
    return puede_moderar(usuario)


def es_responsable(usuario, ficha):
    return usuario.is_authenticated and ficha.responsable_id == usuario.pk


def es_cuidador(usuario, ficha):
    return usuario.is_authenticated and ficha.cuidador_id == usuario.pk


def a_cargo_suspendido(ficha):
    """True si quien tiene al animal a su cargo (el cuidador; si no hay, el responsable) tiene
    una sanción vigente."""
    a_cargo = ficha.cuidador_id or ficha.responsable_id
    return a_cargo is not None and Sancion.objects.vigentes().filter(usuario_id=a_cargo).exists()


def decide_por_la_ficha(usuario, ficha):
    """Quien tiene al animal a su cargo: el cuidador; si no hay, el responsable.

    Decide un moderador si no hay ningún usuario a cargo o si quien lo tiene está suspendido:
    el moderador se hace cargo de la ficha mientras dure la suspensión.
    """
    if not usuario.is_authenticated:
        return False
    a_cargo = ficha.cuidador_id or ficha.responsable_id
    if a_cargo is not None and not a_cargo_suspendido(ficha):
        return usuario.pk == a_cargo
    return es_moderador(usuario)


def tiene_adopcion_registrada(ficha):
    """Un animal adoptado es una ficha en "registrado" con un registro Adopcion.

    La regla es del módulo de adopciones (apps/adopcion/servicios.py).
    """
    from apps.adopcion.servicios import tiene_adopcion_registrada as consulta

    return consulta(ficha)


def tiene_historial(ficha):
    """True si la mascota pasó por un tránsito o una adopción, aunque se haya devuelto.

    Esos registros son de otras personas (el hogar, el adoptante) y la base no deja borrar la
    ficha mientras existan (informe 1.2). Una ficha así no se da de baja: se conserva, como
    la de un animal adoptado.
    """
    return (
        ficha.adopciones.exists() or ficha.alojamientos.exists() or ficha.hitos_sanitarios.exists()
    )


def puede_ver(usuario, ficha):
    """Una ficha privada la ven su responsable, quien la tiene a cargo y los moderadores."""
    if not ficha.es_privada:
        return True
    return es_responsable(usuario, ficha) or es_cuidador(usuario, ficha) or es_moderador(usuario)


def puede_editar(usuario, ficha):
    """El responsable, quien la tiene a cargo o un moderador."""
    return es_responsable(usuario, ficha) or es_cuidador(usuario, ficha) or es_moderador(usuario)


def puede_dar_de_baja(usuario, ficha):
    """Solo el responsable, con la ficha en registrado y sin historial de tránsito o adopción.

    Una adopción registrada también es historial, así que queda cubierta.
    """
    return (
        es_responsable(usuario, ficha)
        and ficha.estado == FichaAnimal.Estado.REGISTRADO
        and not tiene_historial(ficha)
    )
