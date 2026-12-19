import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("publicaciones", "0008_fecha_de_cierre"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ReporteModeracion",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "motivo",
                    models.CharField(
                        choices=[
                            ("ofensivo", "Contenido ofensivo"),
                            ("foto", "Foto que no corresponde"),
                            ("falso", "Datos falsos"),
                            ("repetida", "Publicación repetida"),
                            ("otro", "Otro"),
                        ],
                        max_length=20,
                    ),
                ),
                ("comentario", models.CharField(blank=True, max_length=500)),
                (
                    "estado",
                    models.CharField(
                        choices=[
                            ("pendiente", "Pendiente"),
                            ("resuelto", "Resuelto"),
                            ("descartado", "Descartado"),
                        ],
                        default="pendiente",
                        max_length=20,
                    ),
                ),
                ("fecha", models.DateTimeField(default=django.utils.timezone.now)),
                ("fecha_resolucion", models.DateTimeField(blank=True, null=True)),
                (
                    "publicacion",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="reportes",
                        to="publicaciones.publicacion",
                    ),
                ),
                (
                    "reportante",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="reportes_hechos",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "resuelto_por",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="reportes_resueltos",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["fecha"],
            },
        ),
        migrations.AddConstraint(
            model_name="reportemoderacion",
            constraint=models.UniqueConstraint(
                condition=models.Q(("estado", "pendiente")),
                fields=("publicacion", "reportante"),
                name="reporte_pendiente_unico",
            ),
        ),
    ]
