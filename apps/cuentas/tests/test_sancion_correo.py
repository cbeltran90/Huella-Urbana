from unittest import mock

import pytest
from constance.test import override_config

from apps.cuentas import servicios
from apps.cuentas.models import EstadoCuenta, Rol, Sancion, Usuario

CLAVE = "clave-de-prueba-1"

pytestmark = pytest.mark.django_db


@pytest.fixture
def moderador():
    return Usuario.objects.create_user(
        "moderador@example.com",
        "Moderador",
        CLAVE,
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=Rol.MODERADOR,
    )


@pytest.fixture
def ana():
    return Usuario.objects.create_user(
        "ana@example.com", "Ana", CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )


def sancionar(usuario, moderador, tipo=Sancion.Tipo.TEMPORAL, motivo="Insultos en una publicación"):
    return servicios.sancionar(usuario, tipo, motivo, moderador)


@override_config(DIAS_PRIMERA_SUSPENSION=7)
def test_al_suspender_le_llega_el_motivo_y_hasta_cuando(
    ana, moderador, mailoutbox, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        sancion = sancionar(ana, moderador)

    correo = mailoutbox[0]
    assert correo.to == ["ana@example.com"]
    assert correo.subject == "Tu cuenta en Huella Urbana fue suspendida"
    assert "Motivo: Insultos en una publicación" in correo.body
    assert "La suspensión dura hasta el" in correo.body
    assert sancion.fin.astimezone().strftime("%d/%m/%Y") in correo.body


def test_la_permanente_lo_dice(ana, moderador, mailoutbox, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        sancionar(ana, moderador, tipo=Sancion.Tipo.PERMANENTE)

    assert "La suspensión es permanente." in mailoutbox[0].body


def test_al_levantar_le_avisa_que_puede_volver(
    ana, moderador, mailoutbox, django_capture_on_commit_callbacks
):
    sancion = sancionar(ana, moderador)

    with django_capture_on_commit_callbacks(execute=True):
        servicios.levantar_sancion(sancion, moderador)

    assert len(mailoutbox) == 1
    assert mailoutbox[0].subject == "Ya podés volver a iniciar sesión en Huella Urbana"
    assert mailoutbox[0].to == ["ana@example.com"]


def test_si_la_sancion_no_se_puede_aplicar_no_manda_nada(
    ana, moderador, mailoutbox, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        with pytest.raises(servicios.SancionNoPermitida):
            sancionar(ana, moderador, motivo="   ")

    assert mailoutbox == []


def test_a_una_cuenta_eliminada_no_le_manda_nada(
    ana, moderador, mailoutbox, django_capture_on_commit_callbacks
):
    Usuario.objects.filter(pk=ana.pk).update(estado_cuenta=EstadoCuenta.ELIMINADA)
    ana.refresh_from_db()

    with django_capture_on_commit_callbacks(execute=True):
        sancionar(ana, moderador)

    assert mailoutbox == []


def test_si_falla_el_envio_la_sancion_queda_igual(
    ana, moderador, django_capture_on_commit_callbacks
):
    with mock.patch.object(servicios, "send_mail", side_effect=OSError("sin servidor")):
        with django_capture_on_commit_callbacks(execute=True):
            sancion = sancionar(ana, moderador)

    assert Sancion.objects.filter(pk=sancion.pk).exists()
    assert servicios.esta_suspendido(ana)
