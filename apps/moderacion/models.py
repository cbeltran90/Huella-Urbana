from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class ReporteModeracion(models.Model):
    """Reporte de una publicación indebida y su resolución."""

    class Motivo(models.TextChoices):
        OFENSIVO = "ofensivo", "Contenido ofensivo"
        FOTO = "foto", "Foto que no corresponde"
        FALSO = "falso", "Datos falsos"
        REPETIDA = "repetida", "Publicación repetida"
        OTRO = "otro", "Otro"

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        RESUELTO = "resuelto", "Resuelto"
        DESCARTADO = "descartado", "Descartado"  # reporte infundado

    publicacion = models.ForeignKey(
        "publicaciones.Publicacion", on_delete=models.CASCADE, related_name="reportes"
    )
    reportante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,  # la cuenta puede eliminarse
        related_name="reportes_hechos",
    )
    resuelto_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reportes_resueltos",
    )
    motivo = models.CharField(max_length=20, choices=Motivo.choices)
    comentario = models.CharField(max_length=500, blank=True)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    fecha = models.DateTimeField(default=timezone.now)
    fecha_resolucion = models.DateTimeField(null=True, blank=True)
    # Qué decidió el moderador y, si suspendió al autor, la sanción que salió de este reporte.
    resolucion = models.CharField(max_length=500, blank=True)
    sancion = models.ForeignKey(
        "cuentas.Sancion",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reportes",
    )

    class Meta:
        ordering = ["fecha"]
        constraints = [
            # Una persona no abre dos reportes pendientes sobre la misma publicación.
            models.UniqueConstraint(
                fields=["publicacion", "reportante"],
                condition=Q(estado="pendiente"),
                name="reporte_pendiente_unico",
            ),
        ]

    def __str__(self):
        return f"Reporte {self.pk}: {self.get_motivo_display()}"
