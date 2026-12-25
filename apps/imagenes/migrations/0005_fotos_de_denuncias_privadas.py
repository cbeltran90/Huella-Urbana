"""Mueve a media/privadas/ las fotos de denuncias que se guardaron antes de separarlas."""

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import migrations

PRIVADA = "privadas/"
PUBLICA = "fotos/"


def mover_a_privadas(apps, schema_editor):
    Fotografia = apps.get_model("imagenes", "Fotografia")
    pendientes = Fotografia.objects.filter(denuncia__isnull=False).exclude(
        archivo__startswith=PRIVADA
    )
    for foto in pendientes:
        if not default_storage.exists(foto.archivo):
            continue  # el archivo ya no está: no hay nada que mover
        with default_storage.open(foto.archivo) as origen:
            contenido = origen.read()
        anterior = foto.archivo
        foto.archivo = default_storage.save(
            PRIVADA + anterior.removeprefix(PUBLICA), ContentFile(contenido)
        )
        foto.save(update_fields=["archivo"])
        default_storage.delete(anterior)


class Migration(migrations.Migration):
    dependencies = [("imagenes", "0004_foto_de_la_denuncia")]

    operations = [migrations.RunPython(mover_a_privadas, migrations.RunPython.noop)]
