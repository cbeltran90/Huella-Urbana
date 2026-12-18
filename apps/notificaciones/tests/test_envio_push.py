import json
from datetime import timedelta
from unittest import mock

import pytest
import requests
from constance.test import override_config
from django.contrib.gis.geos import Point
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker
from pywebpush import WebPushException

from apps.cuentas.models import Sancion
from apps.fichas.models import FichaAnimal
from apps.notificaciones import envio
from apps.notificaciones.models import Notificacion, SuscripcionPush
from apps.notificaciones.preferencias import guardar_preferencias
from apps.notificaciones.servicios import notificar
from apps.publicaciones.models import Publicacion

Tipo = Notificacion.Tipo

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.usefixtures("claves_vapid"),
]


@pytest.fixture
def claves_vapid():
    with override_settings(
        VAPID_PUBLIC_KEY="publica", VAPID_PRIVATE_KEY="privada", VAPID_CLAIM_EMAIL="equipo@x.ar"
    ):
        yield


@pytest.fixture
def webpush():
    """Reemplaza el envío real: por defecto, todo sale bien."""
    with mock.patch.object(envio, "webpush") as simulado:
        yield simulado


def suscribir(usuario, nombre="celular"):
    return SuscripcionPush.objects.create(
        usuario=usuario,
        endpoint=f"https://push.example.com/{usuario.pk}/{nombre}",
        clave_p256dh="p256",
        clave_auth="auth",
    )


def fallo_con_estado(estado):
    return WebPushException("falló", response=mock.Mock(status_code=estado))


def datos_enviados(llamada):
    return json.loads(llamada.kwargs["data"])


def test_envia_a_todos_los_dispositivos_y_la_marca(ana, webpush):
    suscribir(ana, "celular")
    suscribir(ana, "compu")
    aviso = notificar(ana, Tipo.NOVEDAD, "Hola", "Mensaje")

    resultado = envio.enviar_pendientes()

    assert webpush.call_count == 2
    aviso.refresh_from_db()
    assert aviso.push_enviado_at is not None
    assert resultado.enviadas == 1


def test_el_push_lleva_titulo_mensaje_y_la_pagina_de_la_ficha(ana, webpush):
    suscribir(ana)
    ficha = baker.make(FichaAnimal, especie="perro")
    notificar(ana, Tipo.FAVORITO, "Novedades de Toto", "Cambió de estado", ficha=ficha)

    envio.enviar_pendientes()

    assert datos_enviados(webpush.call_args) == {
        "titulo": "Novedades de Toto",
        "mensaje": "Cambió de estado",
        "url": reverse("fichas:detalle", args=[ficha.pk]),
    }


def test_con_publicacion_abre_la_publicacion(ana, webpush):
    suscribir(ana)
    publicacion = baker.make(
        Publicacion,
        tipo=Publicacion.Tipo.EXTRAVIO,
        ubicacion=Point(-68.3040, -54.8025, srid=4326),
    )
    notificar(ana, Tipo.VINCULACION, "Aviso", publicacion=publicacion)

    envio.enviar_pendientes()

    assert datos_enviados(webpush.call_args)["url"] == reverse(
        "publicaciones:detalle", args=[publicacion.pk]
    )


def test_sin_ficha_ni_publicacion_abre_mis_avisos(ana, webpush):
    suscribir(ana)
    notificar(ana, Tipo.SISTEMA, "Aviso del sistema")

    envio.enviar_pendientes()

    assert datos_enviados(webpush.call_args)["url"] == reverse("notificaciones:mis_avisos")


def test_firma_con_las_claves_del_sitio(ana, webpush):
    suscribir(ana)
    notificar(ana, Tipo.NOVEDAD, "Hola")

    envio.enviar_pendientes()

    argumentos = webpush.call_args.kwargs
    assert argumentos["vapid_private_key"] == "privada"
    assert argumentos["vapid_claims"] == {"sub": "mailto:equipo@x.ar"}
    assert argumentos["subscription_info"]["keys"] == {"p256dh": "p256", "auth": "auth"}


def test_una_enviada_no_se_vuelve_a_enviar(ana, webpush):
    suscribir(ana)
    notificar(ana, Tipo.NOVEDAD, "Hola")
    envio.enviar_pendientes()

    envio.enviar_pendientes()

    assert webpush.call_count == 1


def test_si_falla_suma_un_reintento_y_queda_pendiente(ana, webpush):
    suscribir(ana)
    aviso = notificar(ana, Tipo.NOVEDAD, "Hola")
    webpush.side_effect = fallo_con_estado(500)

    resultado = envio.enviar_pendientes()

    aviso.refresh_from_db()
    assert aviso.reintentos == 1
    assert aviso.push_enviado_at is None
    assert resultado.fallidas == 1


def test_despues_de_fallar_se_envia_en_la_siguiente_ejecucion(ana, webpush):
    suscribir(ana)
    aviso = notificar(ana, Tipo.NOVEDAD, "Hola")
    webpush.side_effect = [fallo_con_estado(500), None]

    envio.enviar_pendientes()
    envio.enviar_pendientes()

    aviso.refresh_from_db()
    assert aviso.push_enviado_at is not None
    assert aviso.reintentos == 1


def test_un_error_de_conexion_cuenta_como_fallo(ana, webpush):
    suscribir(ana)
    aviso = notificar(ana, Tipo.NOVEDAD, "Hola")
    webpush.side_effect = requests.ConnectionError("sin red")

    envio.enviar_pendientes()

    aviso.refresh_from_db()
    assert aviso.reintentos == 1


@override_config(PUSH_REINTENTOS_MAXIMOS=2)
def test_al_llegar_al_maximo_de_reintentos_deja_de_intentar(ana, webpush):
    suscribir(ana)
    aviso = notificar(ana, Tipo.NOVEDAD, "Hola")
    webpush.side_effect = fallo_con_estado(500)

    for _ in range(4):
        envio.enviar_pendientes()

    aviso.refresh_from_db()
    assert aviso.reintentos == 2
    assert webpush.call_count == 2


@pytest.mark.parametrize("estado", [404, 410])
def test_un_dispositivo_que_ya_no_existe_se_borra(ana, webpush, estado):
    suscribir(ana)
    aviso = notificar(ana, Tipo.NOVEDAD, "Hola")
    webpush.side_effect = fallo_con_estado(estado)

    resultado = envio.enviar_pendientes()

    assert not SuscripcionPush.objects.exists()
    aviso.refresh_from_db()
    assert aviso.push_enviado_at is not None
    assert aviso.reintentos == 0
    assert resultado.suscripciones_borradas == 1


def test_con_un_dispositivo_invalido_y_otro_bueno_se_envia_y_se_borra_el_invalido(ana, webpush):
    viejo = suscribir(ana, "viejo")
    suscribir(ana, "nuevo")
    aviso = notificar(ana, Tipo.NOVEDAD, "Hola")
    webpush.side_effect = lambda **datos: (
        (_ for _ in ()).throw(fallo_con_estado(410))
        if datos["subscription_info"]["endpoint"] == viejo.endpoint
        else None
    )

    envio.enviar_pendientes()

    assert list(SuscripcionPush.objects.values_list("endpoint", flat=True)) == [
        f"https://push.example.com/{ana.pk}/nuevo"
    ]
    aviso.refresh_from_db()
    assert aviso.push_enviado_at is not None


def test_a_una_cuenta_suspendida_no_se_le_envia_pero_queda_resuelta(ana, webpush):
    suscribir(ana)
    Sancion.objects.create(
        usuario=ana,
        email_hash="hash",
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Prueba",
        fin=timezone.now() + timedelta(days=7),
    )
    aviso = notificar(ana, Tipo.NOVEDAD, "Hola")

    resultado = envio.enviar_pendientes()

    webpush.assert_not_called()
    aviso.refresh_from_db()
    assert aviso.push_enviado_at is not None
    assert resultado.descartadas == 1


def test_un_tipo_desactivado_no_se_envia(ana, webpush):
    suscribir(ana)
    guardar_preferencias(ana, set())
    aviso = notificar(ana, Tipo.NOVEDAD, "Hola")

    envio.enviar_pendientes()

    webpush.assert_not_called()
    aviso.refresh_from_db()
    assert aviso.push_enviado_at is not None


def test_las_alertas_sanitarias_se_envian_aunque_todo_este_desactivado(ana, webpush):
    suscribir(ana)
    guardar_preferencias(ana, set())
    notificar(ana, Tipo.ALERTA_SANITARIA, "Alerta")

    envio.enviar_pendientes()

    webpush.assert_called_once()


def test_sin_dispositivos_queda_resuelta_sin_enviar(ana, webpush):
    aviso = notificar(ana, Tipo.NOVEDAD, "Hola")

    envio.enviar_pendientes()

    webpush.assert_not_called()
    aviso.refresh_from_db()
    assert aviso.push_enviado_at is not None


def test_cada_notificacion_va_a_los_dispositivos_de_su_usuario(ana, beto, webpush):
    suscribir(ana)
    del_beto = suscribir(beto)
    notificar(beto, Tipo.NOVEDAD, "Para Beto")

    envio.enviar_pendientes()

    webpush.assert_called_once()
    assert webpush.call_args.kwargs["subscription_info"]["endpoint"] == del_beto.endpoint


def test_respeta_el_limite_de_la_tanda_empezando_por_la_mas_vieja(ana, webpush):
    suscribir(ana)
    vieja = notificar(ana, Tipo.NOVEDAD, "Vieja")
    nueva = notificar(ana, Tipo.NOVEDAD, "Nueva")

    envio.enviar_pendientes(limite=1)

    vieja.refresh_from_db()
    nueva.refresh_from_db()
    assert vieja.push_enviado_at is not None
    assert nueva.push_enviado_at is None


@override_settings(VAPID_PRIVATE_KEY="")
def test_sin_claves_no_envia_ni_marca_nada(ana, webpush):
    suscribir(ana)
    aviso = notificar(ana, Tipo.NOVEDAD, "Hola")

    envio.enviar_pendientes()

    webpush.assert_not_called()
    aviso.refresh_from_db()
    assert aviso.push_enviado_at is None
    assert aviso.reintentos == 0
