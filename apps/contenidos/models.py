from django.conf import settings
from django.db import models
from django.utils import timezone


class EstadoCanil(models.Model):
    """Una actualización del estado de los caniles de Zoonosis (CU-38). Vale la última."""

    actualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,  # la cuenta puede eliminarse
        related_name="+",
    )
    animales_en_adopcion = models.PositiveSmallIntegerField("animales en adopción")
    # Cuántos animales más pueden recibir.
    capacidad_recibir = models.PositiveSmallIntegerField("capacidad de recibir")
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-fecha", "-pk"]
        verbose_name = "estado de los caniles"
        verbose_name_plural = "estados de los caniles"

    def __str__(self):
        return f"Caniles al {timezone.localtime(self.fecha):%d/%m/%Y %H:%M}"
