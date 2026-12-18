from io import StringIO
from unittest import mock

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings

from apps.notificaciones import envio
from apps.notificaciones.models import Notificacion, SuscripcionPush
from apps.notificaciones.servicios import notificar

pytestmark = pytest.mark.django_db

CLAVES = {"VAPID_PUBLIC_KEY": "publica", "VAPID_PRIVATE_KEY": "privada"}


def ejecutar(*argumentos):
    salida, errores = StringIO(), StringIO()
    call_command("enviar_notificaciones", *argumentos, stdout=salida, stderr=errores)
    return salida.getvalue(), errores.getvalue()


def suscribir(usuario):
    SuscripcionPush.objects.create(
        usuario=usuario,
        endpoint=f"https://push.example.com/{usuario.pk}",
        clave_p256dh="p256",
        clave_auth="auth",
    )


@override_settings(**CLAVES)
def test_envia_las_pendientes_y_muestra_el_resumen(ana):
    suscribir(ana)
    aviso = notificar(ana, Notificacion.Tipo.NOVEDAD, "Hola")

    with mock.patch.object(envio, "webpush") as webpush:
        salida, _ = ejecutar()

    webpush.assert_called_once()
    aviso.refresh_from_db()
    assert aviso.push_enviado_at is not None
    assert "Enviadas: 1" in salida


@override_settings(**CLAVES)
def test_sin_pendientes_no_escribe_nada():
    with mock.patch.object(envio, "webpush"):
        salida, errores = ejecutar()

    assert salida == ""
    assert errores == ""


@override_settings(**CLAVES)
def test_con_mas_detalle_muestra_el_resumen_aunque_no_haya_nada():
    with mock.patch.object(envio, "webpush"):
        salida, _ = ejecutar("-v", "2")

    assert "Enviadas: 0" in salida


@override_settings(**CLAVES)
def test_respeta_el_limite(ana):
    suscribir(ana)
    notificar(ana, Notificacion.Tipo.NOVEDAD, "Primera")
    notificar(ana, Notificacion.Tipo.NOVEDAD, "Segunda")

    with mock.patch.object(envio, "webpush"):
        ejecutar("--limite", "1")

    assert Notificacion.objects.filter(push_enviado_at__isnull=True).count() == 1


@override_settings(**CLAVES)
def test_un_limite_invalido_da_error():
    with pytest.raises(CommandError, match="mayor que 0"):
        ejecutar("--limite", "0")


@override_settings(VAPID_PUBLIC_KEY="", VAPID_PRIVATE_KEY="")
def test_sin_claves_avisa_y_no_toca_nada(ana):
    aviso = notificar(ana, Notificacion.Tipo.NOVEDAD, "Hola")

    salida, errores = ejecutar()

    assert "Faltan las claves VAPID" in errores
    aviso.refresh_from_db()
    assert aviso.push_enviado_at is None
