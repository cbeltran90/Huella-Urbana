import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("imagenes", "0001_initial"),
        ("publicaciones", "0006_cantidad_estimada"),
    ]

    operations = [
        migrations.AddField(
            model_name="fotografia",
            name="publicacion",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="fotografias",
                to="publicaciones.publicacion",
            ),
        ),
    ]
