from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.fichas.models import FichaAnimal

# Tope provisorio del cupo que un hogar puede declarar.
MAX_CUPO_DECLARADO = 20


class PerfilTransito(models.Model):
    """Perfil de hogar de tránsito.

    El rol de hogar de tránsito no se guarda en "Usuario.rol": se deriva de tener un perfil
    activo (ver servicios.es_hogar_de_transito). Las especies y los tamaños son los de la
    ficha de animal, para poder compararlos.
    """

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        primary_key=True,
        on_delete=models.CASCADE,
        related_name="perfil_transito",
    )
    # Valores de FichaAnimal.Especie separados por coma, por ejemplo "perro,gato".
    especies_aceptadas = models.CharField("especies que acepta", max_length=60)
    tamano_maximo = models.CharField(
        "tamaño máximo", max_length=20, choices=FichaAnimal.Tamano.choices
    )
    duracion_maxima_dias = models.PositiveSmallIntegerField("duración máxima (días)")
    acepta_medicacion = models.BooleanField("acepta mascotas con medicación", default=False)
    acepta_conducta = models.BooleanField(
        "acepta mascotas con problemas de conducta", default=False
    )
    # True: disponible. False: en pausa hasta "pausa_hasta".
    disponibilidad = models.BooleanField("disponible", default=True)
    pausa_hasta = models.DateField("en pausa hasta", null=True, blank=True)
    cupo_declarado = models.PositiveSmallIntegerField(
        "cupo declarado",
        validators=[MinValueValidator(1), MaxValueValidator(MAX_CUPO_DECLARADO)],
    )
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "perfil de tránsito"
        verbose_name_plural = "perfiles de tránsito"

    def __str__(self):
        return f"Perfil de tránsito de {self.usuario}"

    @property
    def especies(self):
        """Las especies que acepta, como lista."""
        return [especie for especie in self.especies_aceptadas.split(",") if especie]


class Alojamiento(models.Model):
    """Período en que un hogar de tránsito aloja a un animal.

    Está abierto mientras "fecha_fin_real" esté vacía: de ahí salen los animales alojados
    y el cupo libre del hogar (ver servicios.animales_alojados).
    """

    class MotivoFin(models.TextChoices):
        ADOPCION = "adopcion", "Adopción"
        RELEVO = "relevo", "Relevo"
        DEVUELTO = "devuelto", "Devuelto al responsable"

    ficha = models.ForeignKey(FichaAnimal, on_delete=models.PROTECT, related_name="alojamientos")
    hogar = models.ForeignKey(PerfilTransito, on_delete=models.PROTECT, related_name="alojamientos")
    fecha_ingreso = models.DateField(default=timezone.localdate)
    # Ingreso + duración máxima del hogar; se actualiza al extender.
    fecha_fin_prevista = models.DateField()
    extensiones = models.PositiveSmallIntegerField(default=0)
    # Nulo si aún no se avisó; se reinicia al extender.
    aviso_enviado_at = models.DateTimeField(null=True, blank=True)
    fecha_fin_real = models.DateField(null=True, blank=True)
    vacunado_al_ingreso = models.BooleanField(default=False)
    castrado_al_ingreso = models.BooleanField(default=False)
    desparasitado_al_ingreso = models.BooleanField(default=False)
    motivo_fin = models.CharField(max_length=20, choices=MotivoFin.choices, blank=True)

    class Meta:
        ordering = ["-fecha_ingreso"]
        verbose_name = "alojamiento"
        verbose_name_plural = "alojamientos"
        constraints = [
            models.UniqueConstraint(
                fields=["ficha"],
                condition=models.Q(fecha_fin_real__isnull=True),
                name="alojamiento_uno_abierto_por_ficha",
                violation_error_message="La mascota ya está alojada en un hogar.",
            ),
        ]

    def __str__(self):
        return f"{self.ficha} en {self.hogar.usuario}"


class Postulacion(models.Model):
    """Ofrecimiento de una persona para quedarse con un animal que está en adopción.

    La usan los dos caminos: el hogar que se postula para alojarlo (tipo tránsito) y la
    persona que quiere adoptarlo (tipo adopción). Está "activa" mientras es pendiente o
    elegida; una persona solo puede tener una activa por ficha. Cuando la entrega se
    concreta, la elegida pasa a concretada; si no prospera, pasa a descartada.
    """

    class Tipo(models.TextChoices):
        ADOPCION = "adopcion", "Adopción"
        TRANSITO = "transito", "Tránsito"

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        ELEGIDA = "elegida", "Elegida"
        DESCARTADA = "descartada", "Descartada"
        CONCRETADA = "concretada", "Concretada"

    ficha = models.ForeignKey(FichaAnimal, on_delete=models.CASCADE, related_name="postulaciones")
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="postulaciones"
    )
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    # Canal propio con el que quien tiene el animal puede comunicarse (teléfono, correo, etc.).
    contacto = models.CharField("canal de contacto", max_length=120)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["fecha"]
        verbose_name = "postulación"
        verbose_name_plural = "postulaciones"
        constraints = [
            models.UniqueConstraint(
                fields=["ficha", "usuario"],
                condition=models.Q(estado__in=["pendiente", "elegida"]),
                name="postulacion_una_activa_por_ficha_y_usuario",
                violation_error_message="Ya tenés una postulación activa para esta mascota.",
            ),
        ]

    def __str__(self):
        return f"{self.usuario} → {self.ficha} ({self.get_estado_display()})"

    @property
    def activa(self):
        return self.estado in (self.Estado.PENDIENTE, self.Estado.ELEGIDA)


class HitoSanitario(models.Model):
    """Vacunación, desparasitación o castración que registra un hogar de tránsito."""

    class Tipo(models.TextChoices):
        VACUNACION = "vacunacion", "Vacunación"
        DESPARASITACION = "desparasitacion", "Desparasitación"
        CASTRACION = "castracion", "Castración"

    ficha = models.ForeignKey(
        FichaAnimal, on_delete=models.PROTECT, related_name="hitos_sanitarios"
    )
    hogar = models.ForeignKey(
        PerfilTransito, on_delete=models.PROTECT, related_name="hitos_sanitarios"
    )
    alojamiento = models.ForeignKey(
        Alojamiento, on_delete=models.PROTECT, related_name="hitos_sanitarios"
    )
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    fecha = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["fecha"]
        verbose_name = "hito sanitario"
        verbose_name_plural = "hitos sanitarios"
        constraints = [
            models.UniqueConstraint(
                fields=["ficha", "tipo"],
                name="hito_uno_por_tipo_y_ficha",
                violation_error_message="Ese hito ya está registrado para esta mascota.",
            ),
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} de {self.ficha}"


class MovimientoPuntos(models.Model):
    """Puntos que gana un hogar de tránsito."""

    class Concepto(models.TextChoices):
        HITO_SANITARIO = "hito_sanitario", "Hito sanitario"
        TRANSITO_COMPLETADO = "transito_completado", "Tránsito completado"

    hogar = models.ForeignKey(
        PerfilTransito, on_delete=models.PROTECT, related_name="movimientos_puntos"
    )
    concepto = models.CharField(max_length=20, choices=Concepto.choices)
    puntos = models.PositiveSmallIntegerField()
    hito = models.OneToOneField(
        HitoSanitario,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="movimiento_puntos",
    )
    alojamiento = models.OneToOneField(
        Alojamiento,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="movimiento_puntos",
    )
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "movimiento de puntos"
        verbose_name_plural = "movimientos de puntos"
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        concepto="hito_sanitario",
                        hito__isnull=False,
                        alojamiento__isnull=True,
                    )
                    | models.Q(
                        concepto="transito_completado",
                        hito__isnull=True,
                        alojamiento__isnull=False,
                    )
                ),
                name="movimiento_origen_segun_concepto",
                violation_error_message=(
                    "Un movimiento sale de un hito sanitario o de un tránsito completado."
                ),
            ),
        ]

    def __str__(self):
        return f"{self.puntos} puntos para {self.hogar.usuario} ({self.get_concepto_display()})"
