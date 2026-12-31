import logging

from django.db import transaction
from django.utils import timezone

from apps.imagenes.recorte import de_la_foto
from apps.imagenes.servicios import registrar_fotografia

from .models import FichaAnimal
from .transiciones import TransicionInvalida, transicion_permitida

logger = logging.getLogger(__name__)

# Campos que un cambio de estado puede modificar a la vez.
CAMPOS_MODIFICABLES = frozenset(
    {
        "responsable",
        "cuidador",
        "cuidador_contacto",
        "sin_responsable_desde",
        "contacto_externo",
        "es_privada",
    }
)

# Al volver a "registrado" la ficha vuelve a tener responsable: nadie la tiene "a cargo", deja
# de correr el plazo de ausencia y sale del circuito de adopción, así que vuelve a ser privada
# (para su dueño o su adoptante). Lo que pida quien llama manda.
LIMPIEZA_AL_REGISTRAR = {
    "cuidador": None,
    "cuidador_contacto": "",
    "sin_responsable_desde": None,
    "es_privada": True,
}


def _avisar_favoritos(ficha, actor):
    """Ya guardado todo, avisa a quienes la siguen. Si falla, el cambio de estado queda."""
    from apps.favoritos.servicios import avisar_cambio_de_estado  # circular: se importa acá

    transaction.on_commit(lambda: avisar_cambio_de_estado(ficha, actor), robust=True)


@transaction.atomic
def cambiar_estado(ficha, nuevo_estado, *, actor, cambios=None):
    """Pasa la ficha a 'nuevo_estado' si la transición está permitida.

    'actor' es el usuario que lo provoca, o 'None' si lo hace el sistema.
    'cambios' es un diccionario opcional de campos de 'CAMPOS_MODIFICABLES'
    que se guardan junto con el estado, en la misma transacción.

    Lanza 'TransicionInvalida' si el cambio no está permitido y 'ValueError' si 'cambios' incluye
    un campo no modificable. Este es el único camino para cambiar el estado: no se asigna
    'ficha.estado' manualmente.
    """
    cambios = cambios or {}
    no_permitidos = set(cambios) - CAMPOS_MODIFICABLES
    if no_permitidos:
        raise ValueError(
            f"Campos que no se pueden cambiar junto con el estado: {sorted(no_permitidos)}"
        )

    # Se relee el estado desde la base y se bloquea la fila, para no pisar un cambio simultáneo.
    origen = FichaAnimal.objects.select_for_update().only("estado").get(pk=ficha.pk).estado
    if not transicion_permitida(origen, nuevo_estado):
        raise TransicionInvalida(f"No se puede pasar una ficha de {origen} a {nuevo_estado}.")

    if nuevo_estado == FichaAnimal.Estado.REGISTRADO:
        cambios = {**LIMPIEZA_AL_REGISTRAR, **cambios}

    ficha.estado = nuevo_estado
    for campo, valor in cambios.items():
        setattr(ficha, campo, valor)
    ficha.save(update_fields=["estado", *cambios])

    if origen in (FichaAnimal.Estado.EN_ADOPCION, FichaAnimal.Estado.EN_TRANSITO):
        # La publicación de adopción o de tránsito sigue el estado de la ficha.
        from apps.publicaciones import servicios as publicaciones  # circular: se importa acá

        publicaciones.resolver_publicaciones_de_estado(ficha)

    logger.info(
        "Ficha %s: %s -> %s (%s)",
        ficha.pk,
        origen,
        nuevo_estado,
        actor if actor is not None else "sistema",
    )
    _avisar_favoritos(ficha, actor)
    return ficha


# Campos que el usuario carga y edita en la ficha.
CAMPOS_EDITABLES = (
    "nombre",
    "especie",
    "tamano",
    "edad_estimada",
    "color",
    "raza",
    "castrado",
    "desparasitado",
    "vacunado",
    "chip",
    "temperamento",
    "requiere_medicacion",
    "problemas_conducta",
    "compatible_ninos",
    "compatible_animales",
)


def _buscar_duplicados(ficha):
    """Al crear o editar una ficha, deja en la cola del moderador las que se le parecen."""
    from apps.moderacion.duplicados import detectar_duplicados

    detectar_duplicados(ficha)
    return ficha


def crear_ficha(usuario, datos):
    """Alta preventiva: ficha registrada, privada y con el usuario como responsable."""
    datos = {campo: datos[campo] for campo in CAMPOS_EDITABLES if campo in datos}
    return _buscar_duplicados(
        FichaAnimal.objects.create(
            responsable=usuario,
            estado=FichaAnimal.Estado.REGISTRADO,
            es_privada=True,
            **datos,
        )
    )


# Lo que las publicaciones copian de la ficha al crearse.
COPIADOS_A_LA_PUBLICACION = ("especie", "tamano", "raza", "color")


def _actualizar_publicaciones(ficha, campos):
    """Las publicaciones vigentes de la ficha repiten estos datos: se mantienen al día.

    Los filtros del mapa y de los listados usan los datos de la publicación; si no se
    actualizaran, mostrarían los de antes de editar la ficha. Las resueltas son historia.
    """
    from apps.publicaciones.models import Publicacion

    cambios = {
        campo: getattr(ficha, campo) for campo in COPIADOS_A_LA_PUBLICACION if campo in campos
    }
    if cambios:
        ficha.publicaciones.filter(estado=Publicacion.Estado.VIGENTE).update(**cambios)


def editar_ficha(ficha, datos):
    """Edición: solo se tocan los campos de CAMPOS_EDITABLES.

    Las publicaciones vigentes de la ficha reciben los datos que copian (especie, tamaño, raza y
    color).
    """
    campos = [campo for campo in CAMPOS_EDITABLES if campo in datos]
    for campo in campos:
        setattr(ficha, campo, datos[campo])
    ficha.save(update_fields=campos)
    _actualizar_publicaciones(ficha, campos)
    return _buscar_duplicados(ficha)


def agregar_fotografias(ficha, autor, archivos, recortes=()):
    """Guarda las fotos de la ficha. 'ImagenInvalida' si alguna no sirve (la vista decide).

    'recortes': el recorte de la miniatura de cada foto, en el mismo orden (puede faltar).
    """
    fotos = [
        registrar_fotografia(
            archivo=archivo, autor=autor, ficha=ficha, recorte=de_la_foto(recortes, indice)
        )
        for indice, archivo in enumerate(archivos)
    ]
    _buscar_duplicados(ficha)  # con fotos nuevas puede aparecer un parecido visual
    return fotos


class FotoNecesaria(Exception):
    """No se puede quitar la última foto: una publicación vigente la necesita."""


def quitar_fotografias(ficha, ids):
    """Borra las fotos de la ficha cuyos ids se piden (las que no son suyas se ignoran).

    No deja a la ficha sin fotos si tiene una publicación vigente de hallazgo o de adopción:
    FotoNecesaria. Devuelve cuántas borró. Quien llama ya comprobó "permisos.puede_editar".
    """
    from apps.publicaciones.models import Publicacion

    a_quitar = list(ficha.fotografias.filter(pk__in=ids))
    if not a_quitar:
        return 0
    quedan = ficha.fotografias.exclude(pk__in=[foto.pk for foto in a_quitar]).count()
    necesitan_foto = [Publicacion.Tipo.HALLAZGO, Publicacion.Tipo.ADOPCION]
    if (
        quedan == 0
        and ficha.publicaciones.filter(
            tipo__in=necesitan_foto, estado=Publicacion.Estado.VIGENTE
        ).exists()
    ):
        raise FotoNecesaria(
            "No podés quitar todas las fotos: la publicación de esta mascota necesita al menos una."
        )
    for foto in a_quitar:
        foto.delete()  # al borrar la fila también se borra el archivo
    return len(a_quitar)


@transaction.atomic
def dar_de_baja(ficha):
    """Borra la ficha. Quien llama ya comprobó "permisos.puede_dar_de_baja".

    También borra las fichas que se habían fusionado en ella: quedaban solo como rastro y, sin
    la principal, reaparecían como fichas sueltas y sin fotos.
    """
    ficha.fusionadas.all().delete()
    ficha.delete()


def crear_ficha_sin_responsable(datos, *, cuidador=None):
    """Hallazgo: ficha nueva en "sin responsable", pública.

    Si alguien tiene al animal consigo, queda a su cargo y empieza a correr el plazo de
    ausencia. Si no, nadie lo tiene a cargo y el plazo no corre.
    """
    datos = {campo: datos[campo] for campo in CAMPOS_EDITABLES if campo in datos}
    return FichaAnimal.objects.create(
        estado=FichaAnimal.Estado.SIN_RESPONSABLE,
        responsable=None,
        cuidador=cuidador,
        sin_responsable_desde=timezone.localdate() if cuidador else None,
        # Pública: un hallazgo no tiene datos personales y es la ficha que su dueño necesita
        # encontrar. La privada es la ficha preventiva de un dueño.
        es_privada=False,
        **datos,
    )


def crear_ficha_en_adopcion(datos, *, cuidador):
    """Alta directa en adopción: ficha nueva en "en adopción", a cargo de quien la da de alta.

    No tiene responsable (titular) y es pública, porque está en el circuito y quienes se
    postulan necesitan ver sus datos.
    """
    datos = {campo: datos[campo] for campo in CAMPOS_EDITABLES if campo in datos}
    return FichaAnimal.objects.create(
        estado=FichaAnimal.Estado.EN_ADOPCION,
        responsable=None,
        cuidador=cuidador,
        es_privada=False,
        **datos,
    )
