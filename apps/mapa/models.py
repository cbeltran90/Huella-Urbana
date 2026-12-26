from django.conf import settings
from django.contrib.gis.db import models


class ComederoBebedero(models.Model):
    """Comedero o bebedero público, siempre visible en el mapa (CU-23)."""

    class Tipo(models.TextChoices):
        COMEDERO = "comedero", "Comedero"
        BEBEDERO = "bebedero", "Bebedero"
        AMBOS = "ambos", "Comedero y bebedero"

    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,  # la cuenta puede eliminarse
        related_name="+",
    )
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    descripcion = models.CharField("descripción", max_length=200)
    # Exacta: es un lugar público.
    ubicacion = models.PointField("ubicación", srid=4326)

    class Meta:
        ordering = ["-pk"]
        verbose_name = "comedero o bebedero"
        verbose_name_plural = "comederos y bebederos"

    def __str__(self):
        return f"{self.get_tipo_display()} #{self.pk}"
