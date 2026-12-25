from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("imagenes", "0005_fotos_de_denuncias_privadas")]

    operations = [
        migrations.AddField(
            model_name="fotografia",
            name="miniatura",
            field=models.CharField(blank=True, max_length=255),
        ),
    ]
