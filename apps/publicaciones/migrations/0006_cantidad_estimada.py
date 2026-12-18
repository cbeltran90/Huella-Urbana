from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("publicaciones", "0005_domicilio_de_la_publicacion"),
    ]

    operations = [
        migrations.AddField(
            model_name="publicacion",
            name="cantidad_estimada",
            field=models.PositiveSmallIntegerField(default=1, verbose_name="cantidad estimada"),
        ),
    ]
