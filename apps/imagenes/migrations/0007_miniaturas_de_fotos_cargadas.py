"""Genera la miniatura cuadrada (recorte centrado) de las fotos cargadas antes de tenerla."""

import io
import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import migrations
from django.utils import timezone
from PIL import Image, ImageOps, UnidentifiedImageError

# Copiado de apps/imagenes/procesamiento.py: la migración no depende de código que pueda cambiar.
LADO = 288


def _miniatura(contenido):
    # Las fotos guardadas ya están rotadas y sin EXIF: alcanza con recortar y achicar.
    with Image.open(io.BytesIO(contenido)) as img:
        cuadrada = ImageOps.fit(img.convert("RGB"), (LADO, LADO), method=Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    cuadrada.save(buffer, format="JPEG", quality=85, optimize=True)
    return buffer.getvalue()


def generar_miniaturas(apps, schema_editor):
    Fotografia = apps.get_model("imagenes", "Fotografia")
    pendientes = Fotografia.objects.filter(miniatura="", denuncia__isnull=True).exclude(
        archivo__startswith="privadas/"
    )
    for foto in pendientes.iterator():
        if not default_storage.exists(foto.archivo):
            continue  # el archivo ya no está: queda sin miniatura
        try:
            with default_storage.open(foto.archivo) as origen:
                contenido = _miniatura(origen.read())
        except (UnidentifiedImageError, OSError):
            continue  # no se pudo abrir: queda sin miniatura
        ruta = f"miniaturas/{timezone.now():%Y/%m}/{uuid.uuid4().hex}.jpg"
        foto.miniatura = default_storage.save(ruta, ContentFile(contenido))
        foto.save(update_fields=["miniatura"])


class Migration(migrations.Migration):
    dependencies = [("imagenes", "0006_miniatura")]

    operations = [migrations.RunPython(generar_miniaturas, migrations.RunPython.noop)]
