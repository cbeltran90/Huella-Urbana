"""Denuncias de maltrato que prepara un usuario y deriva al CAV."""

from django.conf import settings
from django.contrib.gis.db import models
from django.utils import timezone


class DenunciaMaltrato(models.Model):
    """Denuncia preparada por un usuario y derivada al CAV.

    Solo la ven su autor, los moderadores y los administradores. El envío lo hace la persona
    desde su dispositivo: el sistema guarda el canal que eligió y si declaró haberla enviado.
    Al eliminarse la cuenta del autor solo se conservan la fecha, el canal y la declaración de
    envío.
    """

    class Canal(models.TextChoices):
        WHATSAPP = "whatsapp", "WhatsApp"
        FORMULARIO = "formulario", "Formulario web del CAV"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="denuncias",
    )
    descripcion = models.TextField("descripción", blank=True)
    # Ubicación exacta: la denuncia no es pública. Nula solo si se eliminó la cuenta del autor.
    ubicacion = models.PointField("ubicación", srid=4326, null=True, blank=True)
    # Vacío mientras no eligió ningún canal.
    canal = models.CharField(max_length=20, choices=Canal.choices, blank=True)
    envio_declarado = models.BooleanField("envío declarado", default=False)
    codigo_seguimiento = models.CharField("código de seguimiento", max_length=50, blank=True)
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "denuncia de maltrato"
        verbose_name_plural = "denuncias de maltrato"

    def __str__(self):
        return f"Denuncia #{self.pk}"
