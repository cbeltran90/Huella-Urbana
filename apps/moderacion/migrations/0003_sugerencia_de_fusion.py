import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("fichas", "0005_etiqueta_sin_responsable"),
        ("moderacion", "0002_resolucion_del_reporte"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SugerenciaFusion",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("atributos", models.PositiveSmallIntegerField(default=0)),
                ("similitud", models.FloatField(blank=True, null=True)),
                (
                    "estado",
                    models.CharField(
                        choices=[
                            ("pendiente", "Pendiente"),
                            ("fusionada", "Fusionada"),
                            ("descartada", "No son duplicadas"),
                        ],
                        default="pendiente",
                        max_length=20,
                    ),
                ),
                ("fecha", models.DateTimeField(default=django.utils.timezone.now)),
                ("fecha_resolucion", models.DateTimeField(blank=True, null=True)),
                (
                    "ficha_a",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="fichas.fichaanimal",
                    ),
                ),
                (
                    "ficha_b",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to="fichas.fichaanimal",
                    ),
                ),
                (
                    "principal",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="fichas.fichaanimal",
                    ),
                ),
                (
                    "resuelta_por",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["fecha"],
            },
        ),
        migrations.AddConstraint(
            model_name="sugerenciafusion",
            constraint=models.UniqueConstraint(
                fields=("ficha_a", "ficha_b"), name="sugerencia_fusion_unica"
            ),
        ),
    ]
