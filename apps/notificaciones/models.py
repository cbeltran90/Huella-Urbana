from django.conf import settings
from django.db import models


class Notificacion(models.Model):
    "Notificación de un evento relevante para un usuario"

    class Tipo(models.TextChoices):
        COINCIDENCIA_TRANSITO = "coincidencia_transito", "Coincidencia de tránsito"
        COINCIDENCIA_BUSQUEDA = "coincidencia_busqueda", "Coincidencia de búsqueda"
        FAVORITO = "favorito", "Favorito"
        VINCULACION = "vinculacion", "Vinculación"
        NOVEDAD = "novedad", "Novedad"
        EVENTO = "evento", "Evento"
        VENCIMIENTO_PLAZO = "vencimiento_plazo", "Vencimiento de plazo"
        RESULTADO_POSTULACION = "resultado_postulacion", "Resultado de postulación"
        POSTULACION_RECIBIDA = "postulacion_recibida", "Postulación recibida"
        # La mascota llegó al hogar de tránsito (informe 2.15): antes usaba "Novedad", y quien
        # desactivaba las novedades de los organismos perdía también este aviso.
        INGRESO_TRANSITO = "ingreso_transito", "Ingreso al hogar de tránsito"
        ALERTA_SANITARIA = "alerta_sanitaria", "Alerta sanitaria"
        SISTEMA = "sistema", "Aviso del sistema"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notificaciones",
    )
    tipo = models.CharField(max_length=25, choices=Tipo.choices)
    titulo = models.CharField(max_length=120)
    mensaje = models.TextField(blank=True)
    ficha = models.ForeignKey(
        "fichas.FichaAnimal",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="notificaciones",
    )
    publicacion = models.ForeignKey(
        "publicaciones.Publicacion",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="notificaciones",
    )
    contenido = models.ForeignKey(
        "contenidos.ContenidoInformativo",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="notificaciones",
    )
    leida = models.BooleanField(default=False)
    creada_at = models.DateTimeField(auto_now_add=True)
    push_enviado_at = models.DateTimeField(null=True, blank=True, db_index=True)
    reintentos = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-creada_at"]
        verbose_name = "notificación"
        verbose_name_plural = "notificaciones"

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.titulo}"


class PreferenciaNotificacion(models.Model):
    """Si el usuario quiere recibir por push un tipo de notificación.

    Sin fila para un tipo, ese tipo está activo. Desactivarlo solo detiene su push: la
    notificación igual se guarda en el centro de avisos. Las alertas sanitarias y los
    avisos del sistema no se pueden desactivar.
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="preferencias_notificacion",
    )
    tipo = models.CharField(max_length=25, choices=Notificacion.Tipo.choices)
    activa = models.BooleanField(default=True)

    class Meta:
        verbose_name = "preferencia de notificación"
        verbose_name_plural = "preferencias de notificación"
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "tipo"],
                name="preferencia_una_por_tipo",
                violation_error_message="Ese tipo ya tiene una preferencia guardada.",
            ),
        ]

    def __str__(self):
        estado = "activa" if self.activa else "desactivada"
        return f"{self.get_tipo_display()} ({estado}) de {self.usuario}"


class SuscripcionPush(models.Model):
    """Un navegador o dispositivo donde el usuario aceptó recibir push.

    El endpoint y las claves los entrega el navegador; con ellos se envía el push.
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="suscripciones_push",
    )
    endpoint = models.URLField(max_length=1000, unique=True)
    clave_p256dh = models.CharField(max_length=200)
    clave_auth = models.CharField(max_length=100)

    class Meta:
        verbose_name = "suscripción push"
        verbose_name_plural = "suscripciones push"

    def __str__(self):
        return f"Suscripción push de {self.usuario}"
