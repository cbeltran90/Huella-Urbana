from datetime import timedelta
from io import StringIO

import pytest
from constance import config
from django.core.management import call_command
from django.utils import timezone

from apps.notificaciones.models import Notificacion
from apps.notificaciones.retencion import borrar_leidas_viejas
from apps.notificaciones.servicios import notificar

pytestmark = pytest.mark.django_db


def aviso(usuario, *, dias, leida):
    """Una notificación creada hace 'dias' días."""
    notificacion = notificar(usuario, Notificacion.Tipo.EVENTO, "Jornada de vacunación")
    Notificacion.objects.filter(pk=notificacion.pk).update(
        creada_at=timezone.now() - timedelta(days=dias), leida=leida
    )
    return notificacion


def test_borra_solo_las_leidas_mas_viejas_que_el_plazo(ana):
    plazo = config.DIAS_RETENCION_NOTIFICACIONES
    vieja_leida = aviso(ana, dias=plazo + 1, leida=True)
    reciente_leida = aviso(ana, dias=plazo - 1, leida=True)
    vieja_sin_leer = aviso(ana, dias=plazo + 1, leida=False)

    assert borrar_leidas_viejas() == 1

    quedan = set(Notificacion.objects.values_list("pk", flat=True))
    assert vieja_leida.pk not in quedan
    assert {reciente_leida.pk, vieja_sin_leer.pk} <= quedan


def test_correrla_de_nuevo_no_borra_nada_mas(ana):
    aviso(ana, dias=config.DIAS_RETENCION_NOTIFICACIONES + 1, leida=True)
    borrar_leidas_viejas()

    assert borrar_leidas_viejas() == 0


def test_el_comando_dice_cuantas_borro(ana):
    aviso(ana, dias=config.DIAS_RETENCION_NOTIFICACIONES + 1, leida=True)
    salida = StringIO()

    call_command("borrar_notificaciones_viejas", stdout=salida)

    assert "Notificaciones leídas borradas: 1" in salida.getvalue()
