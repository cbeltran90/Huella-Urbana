from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("publicaciones", "0007_derivado_al_cav"),
    ]

    operations = [
        migrations.AddField(
            model_name="publicacion",
            name="fecha_cierre",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
