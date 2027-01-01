from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("publicaciones", "0008_fecha_de_cierre"),
    ]

    operations = [
        migrations.AddField(
            model_name="publicacion",
            name="resultado",
            field=models.CharField(
                blank=True,
                choices=[
                    ("resuelto", "Apareció o volvió con su dueño"),
                    ("cancelado", "Cancelado (ya no se busca)"),
                ],
                default="",
                max_length=20,
            ),
            preserve_default=False,
        ),
    ]
