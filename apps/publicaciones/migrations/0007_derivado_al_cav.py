from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("publicaciones", "0006_cantidad_estimada"),
    ]

    operations = [
        migrations.AddField(
            model_name="publicacion",
            name="derivado_al_cav",
            field=models.BooleanField(default=False),
        ),
    ]
