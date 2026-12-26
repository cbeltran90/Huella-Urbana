import re

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.publicaciones.telefonos import enlace_whatsapp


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


class ContactoUtil(models.Model):
    """Una entrada del directorio de contactos útiles (CU-60 y CU-61)."""

    class Tipo(models.TextChoices):  # en el orden en que se muestran
        ZOONOSIS = "zoonosis", "Zoonosis"
        ORGANISMO = "organismo", "Organismos públicos"
        VETERINARIA = "veterinaria", "Veterinarias"
        REFUGIO = "refugio", "Refugios"
        OTRO = "otro", "Otros"

    nombre = models.CharField(max_length=100)
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    url = models.URLField("sitio web", blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    whatsapp = models.CharField("WhatsApp", max_length=30, blank=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "contacto útil"
        verbose_name_plural = "contactos útiles"

    def __str__(self):
        return self.nombre

    def medios(self):
        """Los medios cargados, cada uno con el enlace que lo abre."""
        medios = [
            ("Sitio web", self.url, self.url),
            ("Teléfono", self.telefono, "tel:" + re.sub(r"[^0-9+]", "", self.telefono)),
            ("WhatsApp", self.whatsapp, enlace_whatsapp(self.whatsapp)),
        ]
        return [
            {"nombre": nombre, "texto": texto, "enlace": enlace}
            for nombre, texto, enlace in medios
            if texto
        ]
