import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cuentas", "0007_perfil_adoptante"),
        ("moderacion", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="reportemoderacion",
            name="resolucion",
            field=models.CharField(blank=True, max_length=500),
        ),
        migrations.AddField(
            model_name="reportemoderacion",
            name="sancion",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reportes",
                to="cuentas.sancion",
            ),
        ),
    ]
