import pytest
from django.db import IntegrityError, transaction

from apps.cuentas.models import EstadoCuenta, Usuario
from apps.notificaciones.models import Notificacion, PreferenciaNotificacion, SuscripcionPush

CLAVE = "clave-de-prueba-1"
ENDPOINT = "https://push.example.com/abc123"

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )


def suscribir(usuario, endpoint=ENDPOINT):
    return SuscripcionPush.objects.create(
        usuario=usuario, endpoint=endpoint, clave_p256dh="p256", clave_auth="auth"
    )


def test_existe_el_tipo_aviso_del_sistema():
    assert Notificacion.Tipo.SISTEMA.label == "Aviso del sistema"


def test_una_preferencia_nace_activa():
    preferencia = PreferenciaNotificacion.objects.create(
        usuario=crear_usuario("ana"), tipo=Notificacion.Tipo.FAVORITO
    )

    assert preferencia.activa is True


def test_un_usuario_tiene_una_sola_preferencia_por_tipo():
    ana = crear_usuario("ana")
    PreferenciaNotificacion.objects.create(usuario=ana, tipo=Notificacion.Tipo.FAVORITO)

    with pytest.raises(IntegrityError), transaction.atomic():
        PreferenciaNotificacion.objects.create(usuario=ana, tipo=Notificacion.Tipo.FAVORITO)


def test_dos_usuarios_pueden_tener_preferencia_del_mismo_tipo():
    for nombre in ("ana", "beto"):
        PreferenciaNotificacion.objects.create(
            usuario=crear_usuario(nombre), tipo=Notificacion.Tipo.FAVORITO, activa=False
        )

    assert PreferenciaNotificacion.objects.count() == 2


def test_un_usuario_puede_tener_varios_dispositivos():
    ana = crear_usuario("ana")
    suscribir(ana, "https://push.example.com/celular")
    suscribir(ana, "https://push.example.com/compu")

    assert ana.suscripciones_push.count() == 2


def test_el_mismo_endpoint_no_se_registra_dos_veces():
    suscribir(crear_usuario("ana"))

    with pytest.raises(IntegrityError), transaction.atomic():
        suscribir(crear_usuario("beto"))
