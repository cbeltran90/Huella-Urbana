"""Hitos sanitarios que registra un hogar de tránsito y los puntos que suman."""

from constance import config
from django.db import transaction

from apps.cuentas.servicios import esta_suspendido
from apps.fichas.models import FichaAnimal
from apps.fichas.servicios import editar_ficha

from .models import Alojamiento, HitoSanitario, MovimientoPuntos

# Por tipo de hito: el dato de la ficha que marca. En el alojamiento, el mismo nombre con
# "_al_ingreso" guarda si ya estaba cumplido cuando la mascota llegó al hogar.
CAMPO_FICHA = {
    HitoSanitario.Tipo.VACUNACION: "vacunado",
    HitoSanitario.Tipo.DESPARASITACION: "desparasitado",
    HitoSanitario.Tipo.CASTRACION: "castrado",
}
PARAMETRO_PUNTOS = {
    HitoSanitario.Tipo.VACUNACION: "PUNTOS_VACUNACION",
    HitoSanitario.Tipo.DESPARASITACION: "PUNTOS_DESPARASITACION",
    HitoSanitario.Tipo.CASTRACION: "PUNTOS_CASTRACION",
}
ESTADOS_A_CARGO = (FichaAnimal.Estado.EN_TRANSITO, FichaAnimal.Estado.EN_ADOPCION)

MENSAJE_NO_PUEDE = (
    "Solo el hogar de tránsito que tiene a la mascota puede registrar un hito sanitario."
)
MENSAJE_TIPO_INVALIDO = "Elegí un hito de la lista."


class HitoNoPermitido(ValueError):
    """No se puede registrar el hito; el mensaje se puede mostrar."""


def alojamiento_a_cargo(usuario, ficha):
    """El alojamiento abierto de la ficha en el hogar de este usuario, o None.

    La ficha tiene que estar en tránsito, o en adopción mientras siga en el hogar (por
    ejemplo, cuando se publicó la búsqueda de relevo).
    """
    if not usuario.is_authenticated or ficha.estado not in ESTADOS_A_CARGO:
        return None
    return (
        Alojamiento.objects.filter(ficha=ficha, hogar__usuario=usuario, fecha_fin_real__isnull=True)
        .select_related("hogar")
        .first()
    )


def puede_registrar_hito(usuario, ficha):
    """True si el usuario es el hogar que tiene hoy a la mascota y no está suspendido."""
    return alojamiento_a_cargo(usuario, ficha) is not None and not esta_suspendido(usuario)


def registrar_hito(ficha, tipo, actor):
    """El hogar registra una vacunación, desparasitación o castración.

    Marca el dato en la ficha y deja el hito registrado. Acredita los puntos del parámetro
    solo si el hito no estaba cumplido al ingreso ni registrado antes para esta mascota,
    por cualquier hogar. Devuelve el movimiento de puntos, o None si no sumó.
    Lanza HitoNoPermitido si el tipo no existe o el actor no puede; no cambia nada.
    """
    if tipo not in HitoSanitario.Tipo.values:
        raise HitoNoPermitido(MENSAJE_TIPO_INVALIDO)
    with transaction.atomic():
        actual = FichaAnimal.objects.select_for_update().get(pk=ficha.pk)
        alojamiento = alojamiento_a_cargo(actor, actual)
        if alojamiento is None or esta_suspendido(actor):
            raise HitoNoPermitido(MENSAJE_NO_PUEDE)
        campo = CAMPO_FICHA[tipo]
        if not getattr(actual, campo):
            editar_ficha(actual, {campo: True})
        hito, creado = HitoSanitario.objects.get_or_create(
            ficha=actual,
            tipo=tipo,
            defaults={"hogar": alojamiento.hogar, "alojamiento": alojamiento},
        )
        movimiento = None
        if creado and not getattr(alojamiento, f"{campo}_al_ingreso"):
            movimiento = MovimientoPuntos.objects.create(
                hogar=alojamiento.hogar,
                concepto=MovimientoPuntos.Concepto.HITO_SANITARIO,
                puntos=getattr(config, PARAMETRO_PUNTOS[tipo]),
                hito=hito,
            )
    ficha.refresh_from_db()
    return movimiento
