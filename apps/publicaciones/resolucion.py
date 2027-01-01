"""Resolución de un caso de extravío (CU-14)."""

from django.db import transaction

from apps.fichas.models import FichaAnimal
from apps.fichas.permisos import es_cuidador, es_moderador
from apps.fichas.servicios import cambiar_estado

from . import avistamientos
from .listados import TIPOS_PERDIDOS
from .models import Publicacion


def publicaciones_del_caso(ficha):
    """El caso abierto: las publicaciones vigentes de extravío y hallazgo de la ficha."""
    return ficha.publicaciones.filter(estado=Publicacion.Estado.VIGENTE, tipo__in=TIPOS_PERDIDOS)


def puede_resolver(usuario, ficha):
    """El responsable, el autor de una publicación del caso o un moderador (CU-14).

    Si la ficha no tiene un responsable que sea usuario, solo un moderador (extensión 1A).
    """
    if not usuario.is_authenticated or not publicaciones_del_caso(ficha).exists():
        return False
    if es_moderador(usuario):
        return True
    if ficha.responsable_id is None:
        return False
    return (
        ficha.responsable_id == usuario.pk
        or publicaciones_del_caso(ficha).filter(autor=usuario).exists()
    )


@transaction.atomic
def resolver_caso(ficha, usuario, resultado=Publicacion.Resultado.RESUELTO):
    """Cierra el caso: pasa a resueltas sus publicaciones de extravío y hallazgo.

    Guarda cómo terminó (RF3.6): resuelto o cancelado. Siguen vinculadas a la ficha, como parte
    de su historia. Devuelve cuántas se resolvieron.
    Si la ficha ya tiene a su dueño a cargo, quien la tenía se la devuelve: deja de estar a su
    cargo, como en "confirmar_dueno".
    """
    if not puede_resolver(usuario, ficha):
        raise PermissionError("No podés resolver este caso.")
    _verificar_resultado(resultado)
    resueltas = _cerrar(ficha, resultado)
    _soltar_al_cuidador(ficha)
    return resueltas


def _soltar_al_cuidador(ficha):
    """El caso terminó: quien tenía a la mascota deja de estar a su cargo.

    Solo con un responsable y la ficha en registrado. Sin responsable, el cuidador es quien la
    tiene; en tránsito o en adopción, es el hogar o quien la da."""
    if ficha.estado != FichaAnimal.Estado.REGISTRADO or ficha.responsable_id is None:
        return
    if ficha.cuidador_id is None and not ficha.cuidador_contacto:
        return
    ficha.cuidador = None
    ficha.cuidador_contacto = ""
    ficha.save(update_fields=["cuidador", "cuidador_contacto"])


def _verificar_resultado(resultado):
    if resultado not in Publicacion.Resultado.values:
        raise ValueError("Ese resultado no existe.")


def _cerrar(ficha, resultado=Publicacion.Resultado.RESUELTO):
    return publicaciones_del_caso(ficha).update(
        estado=Publicacion.Estado.RESUELTA, resultado=resultado
    )


def extravios_del_caso(ficha):
    """Los extravíos vigentes de la ficha publicados por un usuario: su autor puede ser el dueño."""
    return (
        publicaciones_del_caso(ficha)
        .filter(tipo=Publicacion.Tipo.EXTRAVIO, autor__isnull=False)
        .select_related("autor")
    )


def puede_confirmar_dueno(usuario, ficha):
    """Quien tiene al animal a su cargo o un moderador, en una ficha sin responsable con un
    extravío vinculado (CU-14, extensión 2A)."""
    if ficha.estado != FichaAnimal.Estado.SIN_RESPONSABLE:
        return False
    if not extravios_del_caso(ficha).exists():
        return False
    return es_cuidador(usuario, ficha) or es_moderador(usuario)


@transaction.atomic
def confirmar_dueno(ficha, extravio, usuario):
    """El autor del extravío es el dueño: la ficha pasa a registrado con esa persona como
    responsable (transición 4) y el caso se cierra.

    Quien lo tenía a cargo se lo devuelve: deja de estar a su cargo y el plazo de ausencia
    deja de correr.
    """
    if not puede_confirmar_dueno(usuario, ficha):
        raise PermissionError("No podés confirmar al dueño de esta ficha.")
    if not extravios_del_caso(ficha).filter(pk=extravio.pk).exists():
        raise ValueError("Ese extravío no es parte del caso de esta ficha.")
    cambiar_estado(
        ficha,
        FichaAnimal.Estado.REGISTRADO,
        actor=usuario,
        cambios={"responsable": extravio.autor, "cuidador": None, "sin_responsable_desde": None},
    )
    return _cerrar(ficha)


def como_se_retira(publicacion, usuario):
    """Qué ofrece «Mis publicaciones» para retirar una publicación propia.

    "resolver": un extravío o un hallazgo se retira cerrando su caso.
    "moderador": el caso es de una ficha sin responsable y solo lo cierra un moderador.
    "ficha": adopción y tránsito no se retiran desde acá; siguen el estado de la ficha.
    "suelta": el extravío o el hallazgo quedó sin ficha; su autor lo retira directamente.
    """
    if publicacion.tipo in (Publicacion.Tipo.ADOPCION, Publicacion.Tipo.TRANSITO):
        return "ficha"
    if avistamientos.es_avistamiento(publicacion):  # 4C: se retira cerrándolo
        return "cerrar" if avistamientos.puede_cerrar(publicacion, usuario) else None
    if publicacion.tipo not in TIPOS_PERDIDOS:
        return None
    if publicacion.ficha is None:
        return "suelta" if puede_retirar_suelta(publicacion, usuario) else None
    if puede_resolver(usuario, publicacion.ficha):
        return "resolver"
    return "moderador"


def es_suelta(publicacion):
    """Un extravío o un hallazgo vigente que quedó sin ficha (se desvinculó o la ficha se dio
    de baja): no hay caso que cerrar, solo la publicación."""
    return (
        publicacion.tipo in TIPOS_PERDIDOS
        and publicacion.ficha_id is None
        and publicacion.estado == Publicacion.Estado.VIGENTE
    )


def puede_retirar_suelta(publicacion, usuario):
    """Su autor o un moderador."""
    return bool(
        usuario.is_authenticated
        and es_suelta(publicacion)
        and (publicacion.autor_id == usuario.pk or es_moderador(usuario))
    )


def retirar_suelta(publicacion, usuario, resultado=Publicacion.Resultado.RESUELTO):
    """La publicación sin ficha pasa a resuelta, con su resultado. PermissionError si no puede."""
    if not puede_retirar_suelta(publicacion, usuario):
        raise PermissionError("No podés retirar esta publicación.")
    _verificar_resultado(resultado)
    publicacion.estado = Publicacion.Estado.RESUELTA
    publicacion.resultado = resultado
    publicacion.save(update_fields=["estado", "resultado"])
