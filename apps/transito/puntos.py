"""Cierre de un alojamiento y puntos por tránsito completado"""

from constance import config
from django.utils import timezone

from .models import Alojamiento, MovimientoPuntos

# Motivos de cierre con los que el tránsito cuenta como completado.
MOTIVOS_COMPLETADO = (Alojamiento.MotivoFin.ADOPCION, Alojamiento.MotivoFin.RELEVO)


def cerrar_alojamiento(ficha, motivo):
    """Cierra hoy el alojamiento abierto de la ficha y lo devuelve; None si no había.

    Libera la plaza del hogar. Si termina por adopción o por relevo y duró al menos los días
    del parámetro, acredita al hogar los puntos por tránsito completado. Es el único lugar
    donde se cierra un alojamiento. Quien la llama maneja la transacción. Lanza ValueError
    si el motivo no es uno de Alojamiento.MotivoFin.
    """
    if motivo not in Alojamiento.MotivoFin.values:
        raise ValueError(f"Motivo de cierre inválido: {motivo!r}")
    alojamiento = (
        Alojamiento.objects.select_for_update()
        .select_related("hogar")
        .filter(ficha=ficha, fecha_fin_real__isnull=True)
        .first()
    )
    if alojamiento is None:
        return None
    hoy = timezone.localdate()
    alojamiento.fecha_fin_real = hoy
    alojamiento.motivo_fin = motivo
    alojamiento.save(update_fields=["fecha_fin_real", "motivo_fin"])
    duracion = (hoy - alojamiento.fecha_ingreso).days
    if motivo in MOTIVOS_COMPLETADO and duracion >= config.DIAS_MINIMOS_TRANSITO_PUNTOS:
        MovimientoPuntos.objects.create(
            hogar=alojamiento.hogar,
            concepto=MovimientoPuntos.Concepto.TRANSITO_COMPLETADO,
            puntos=config.PUNTOS_TRANSITO_COMPLETADO,
            alojamiento=alojamiento,
        )
    return alojamiento
