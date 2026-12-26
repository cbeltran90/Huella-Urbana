from django.conf import settings
from django.db import models

from apps.fichas.models import FichaAnimal


class BusquedaGuardada(models.Model):
    """Tipo de animal que busca un usuario, para avisarle cuando haya uno en adopción (CU-32).

    El tamaño y el color son opcionales: vacíos, sirve cualquiera.
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="busquedas",
    )
    especie = models.CharField(max_length=20, choices=FichaAnimal.Especie.choices)
    tamano = models.CharField(
        "tamaño", max_length=20, choices=FichaAnimal.Tamano.choices, blank=True
    )
    color = models.CharField(max_length=60, blank=True)

    class Meta:
        ordering = ["-id"]
        verbose_name = "búsqueda guardada"
        verbose_name_plural = "búsquedas guardadas"

    def __str__(self):
        return f"Búsqueda #{self.pk}"
