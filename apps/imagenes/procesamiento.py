import io

from PIL import Image, ImageOps, UnidentifiedImageError

from .recorte import caja

MAX_LADO = 1600
# El doble de lo que se muestra (144 px), para que se vea nítida en pantallas de alta densidad.
LADO_MINIATURA = 288
MAX_BYTES = 10 * 1024 * 1024
FORMATOS_PERMITIDOS = {"JPEG", "PNG", "WEBP"}


class ImagenInvalida(Exception):
    """La imagen subida no se puede procesar."""


def abrir_y_limpiar(archivo) -> Image.Image:
    """Devuelve una imagen RGB sin metadatos, rotada según su EXIF y reducida."""
    if archivo.size > MAX_BYTES:
        raise ImagenInvalida("La imagen supera los 10 MB.")

    try:
        Image.open(archivo).verify()  # detecta archivos corruptos
        archivo.seek(0)
        img = Image.open(archivo)
        if img.format not in FORMATOS_PERMITIDOS:
            raise ImagenInvalida("Formato no permitido (usá JPEG, PNG o WEBP).")
        # La orientación se aplica ANTES de perder el EXIF; si no, la foto queda de costado.
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
    except ImagenInvalida:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ImagenInvalida("El archivo no es una imagen válida.") from exc

    img.thumbnail((MAX_LADO, MAX_LADO))
    img.info.clear()  # sin EXIF, sin GPS, sin perfiles embebidos
    return img


def a_jpeg_bytes(img: Image.Image) -> bytes:
    """Re-codifica a JPEG. No se pasa `exif=`, así que no se escribe ningún metadato."""
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=85, optimize=True)
    return buffer.getvalue()


def miniatura_cuadrada(img: Image.Image, recorte=None) -> Image.Image:
    """Copia cuadrada de LADO_MINIATURA (la foto original no cambia).

    Con "recorte" (apps/imagenes/recorte.py) se usa el cuadrado que eligió el usuario; sin él,
    se recorta al centro.
    """
    lado = (LADO_MINIATURA, LADO_MINIATURA)
    if recorte is None:
        return ImageOps.fit(img, lado, method=Image.Resampling.LANCZOS)
    cuadrado = img.crop(caja(recorte, *img.size))
    return cuadrado.resize(lado, Image.Resampling.LANCZOS)
