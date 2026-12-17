"""Etiqueta de urgente de las publicaciones de adopción y tránsito (CU-18)."""

from apps.fichas.permisos import es_moderador

from .models import Publicacion

TIPOS_CON_ETIQUETA = (Publicacion.Tipo.ADOPCION, Publicacion.Tipo.TRANSITO)


def puede_marcar(usuario, publicacion):
    """Quien tiene al animal a su cargo: el cuidador; si no hay, el responsable; si no hay
    ningún usuario a cargo, un moderador (misma regla que para elegir adoptante u hogar).
    La publicación tiene que estar vigente y ser de adopción o de tránsito.
    """
    if not usuario.is_authenticated or publicacion.ficha_id is None:
        return False
    if publicacion.estado != Publicacion.Estado.VIGENTE:
        return False
    if publicacion.tipo not in TIPOS_CON_ETIQUETA:
        return False
    ficha = publicacion.ficha
    a_cargo = ficha.cuidador_id or ficha.responsable_id
    if a_cargo is not None:
        return usuario.pk == a_cargo
    return es_moderador(usuario)


def marcar(publicacion, usuario, *, urgente):
    """Aplica (urgente=True) o retira (urgente=False) la etiqueta. PermissionError si no puede.

    Si el animal cambia de custodia la etiqueta se retira sola: la publicación vigente se
    resuelve (ver servicios.resolver_publicaciones_de_estado) y la nueva sale sin etiqueta.
    """
    if not puede_marcar(usuario, publicacion):
        raise PermissionError("No podés cambiar la urgencia de esta publicación.")
    publicacion.etiqueta_urgente = urgente
    publicacion.save(update_fields=["etiqueta_urgente"])
    return publicacion
