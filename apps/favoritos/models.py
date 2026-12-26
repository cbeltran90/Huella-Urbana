from django.conf import settings
from django.db import models

from apps.fichas.models import FichaAnimal


class Favorito(models.Model):
    """Ficha disponible que un usuario marca para seguirla (CU-22)."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favoritos"
    )
    ficha = models.ForeignKey(FichaAnimal, on_delete=models.CASCADE, related_name="favoritos")

    class Meta:
        ordering = ["-id"]
        verbose_name = "favorito"
        verbose_name_plural = "favoritos"
        constraints = [
            models.UniqueConstraint(fields=["usuario", "ficha"], name="favorito_unico"),
        ]

    def __str__(self):
        return f"Favorito #{self.pk}"
