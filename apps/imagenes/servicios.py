import logging
import uuid
from concurrent.futures import ThreadPoolExecutor

from constance import config
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db.models import Q
from django.utils import timezone

from . import hashing, vision
from .models import Fotografia
from .procesamiento import (  # noqa: F401
    ImagenInvalida,
    a_jpeg_bytes,
    abrir_y_limpiar,
    miniatura_cuadrada,
)

logger = logging.getLogger(__name__)

# Si la verificación tarda más, la foto se guarda igual y sin marca.
TIMEOUT_VERIFICACION = 10

_ejecutor = ThreadPoolExecutor(max_workers=2)


CARPETA_PUBLICA = "fotos"
# Las fotos de denuncias: Caddy no las sirve directo, solo las entrega la vista con permisos.
CARPETA_PRIVADA = "privadas"
CARPETA_MINIATURAS = "miniaturas"


def _guardar(contenido: bytes, carpeta: str) -> str:
    ahora = timezone.now()
    ruta = f"{carpeta}/{ahora:%Y/%m}/{uuid.uuid4().hex}.jpg"
    return default_storage.save(ruta, ContentFile(contenido))


def _guardar_en_media(contenido: bytes, *, privada: bool = False) -> str:
    return _guardar(contenido, CARPETA_PRIVADA if privada else CARPETA_PUBLICA)


def _guardar_miniatura(img, recorte=None) -> str:
    return _guardar(a_jpeg_bytes(miniatura_cuadrada(img, recorte)), CARPETA_MINIATURAS)


def _fotos_de_otros(autor, ficha):
    """Fotos con las que se compara: se ignoran las de la misma ficha, las del mismo autor y
    las de denuncias, que son privadas."""
    otras = Fotografia.objects.filter(denuncia__isnull=True)
    if ficha is not None:
        otras = otras.exclude(ficha=ficha)
    if autor is not None:
        # Las que subió el mismo autor. En las viejas, sin dato de quién las subió, se mira al
        # responsable de la ficha.
        propias = Q(subida_por=autor) | Q(subida_por__isnull=True, ficha__responsable=autor)
        otras = otras.exclude(propias)
    return otras


def _es_repetida(otras, sha256, phash):
    if otras.filter(hash_sha256=sha256).exists():
        return True
    existentes = otras.exclude(hash_perceptual="").values_list("hash_perceptual", flat=True)
    return hashing.hay_repetida(phash, existentes, config.UMBRAL_PHASH)


def _verificar(img):
    """(embedding en bytes o None, hay animal o None). Si falla o tarda de más: (None, None)."""
    futuro = _ejecutor.submit(vision.analizar, img)
    try:
        vector, hay_animal = futuro.result(timeout=TIMEOUT_VERIFICACION)
    except Exception:  # modelo ausente, onnxruntime caído, tiempo agotado...
        logger.exception("La verificación falló; se guarda sin marca")
        return None, None
    return vision.a_bytes(vector), hay_animal


def registrar_fotografia(
    *, archivo, autor=None, ficha=None, verificar=True, privada=False, recorte=None
) -> Fotografia:
    """Valida, limpia, calcula hashes y guarda la foto.

    Lanza ImagenInvalida si el archivo no es una imagen: la vista decide qué mostrar.
    Una foto repetida o sin animal no se rechaza: se guarda con marca de revisión.
    Si la verificación falla, se guarda igual y sin marca. "autor" queda como quien la subió.
    Con "verificar" en False (las fotos de una denuncia, que no se publican) solo se valida,
    se limpia y se recodifica: no se busca si es repetida ni si tiene un animal.
    Con "privada" se guarda en media/privadas/, que Caddy no sirve directo.
    Salvo las privadas, se guarda también una miniatura cuadrada para las vistas previas, con
    el "recorte" que eligió el usuario (apps/imagenes/recorte.py) o, sin él, al centro.
    """
    img = abrir_y_limpiar(archivo)
    contenido = a_jpeg_bytes(img)
    sha256 = hashing.sha256_hex(contenido)
    phash = hashing.phash_hex(img)

    embedding, hay_animal, motivo = None, None, ""
    if verificar:
        repetida = _es_repetida(_fotos_de_otros(autor, ficha), sha256, phash)
        embedding, hay_animal = _verificar(img)
        if repetida:
            motivo = Fotografia.MotivoRevision.DUPLICADA
        elif hay_animal is False:
            motivo = Fotografia.MotivoRevision.SIN_ANIMAL

    return Fotografia.objects.create(
        archivo=_guardar_en_media(contenido, privada=privada),
        miniatura="" if privada else _guardar_miniatura(img, recorte),
        hash_sha256=sha256,
        hash_perceptual=phash,
        embedding=embedding,
        tiene_animal=hay_animal,
        motivo_revision=motivo,
        ficha=ficha,
        subida_por=autor,
    )
