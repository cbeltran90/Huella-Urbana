from datetime import timedelta

import pytest
from constance.test import override_config
from django.urls import reverse
from django.utils import timezone

from apps.cuentas import servicios
from apps.cuentas.models import EstadoCuenta, Rol, Sancion, Usuario

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
MOTIVO = "Insultos en una publicación"

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


@pytest.fixture
def moderador(client):
    usuario = crear("mod@example.com", "Moderadora", Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def ana():
    return crear("ana@example.com", "Ana")


def ficha(client, usuario):
    return client.get(reverse("cuentas:moderacion_usuario", args=[usuario.pk]))


def suspender(client, usuario, tipo="temporal", motivo=MOTIVO):
    return client.post(
        reverse("cuentas:moderacion_suspender", args=[usuario.pk]),
        {"tipo": tipo, "motivo": motivo},
    )


def levantar(client, usuario):
    return client.post(reverse("cuentas:moderacion_levantar", args=[usuario.pk]))


def test_sin_suspensiones_previas_sugiere_la_temporal(client, moderador, ana):
    respuesta = ficha(client, ana)

    assert respuesta.context["form"].initial["tipo"] == Sancion.Tipo.TEMPORAL
    assert "Suspender cuenta" in respuesta.content.decode()


def test_con_una_suspension_previa_sugiere_la_permanente(client, moderador, ana):
    ahora = timezone.now()
    Sancion.objects.create(
        usuario=ana,
        email_hash=ana.email_hash,
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Spam",
        inicio=ahora - timedelta(days=30),
        fin=ahora - timedelta(days=23),
    )

    respuesta = ficha(client, ana)

    assert respuesta.context["form"].initial["tipo"] == Sancion.Tipo.PERMANENTE
    assert "se sugiere la permanente" in respuesta.content.decode()


@override_config(DIAS_PRIMERA_SUSPENSION=7)
def test_suspende_por_los_dias_configurados_y_avisa_por_correo(
    client, moderador, ana, mailoutbox, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        respuesta = suspender(client, ana)

    sancion = Sancion.objects.get(usuario=ana)
    assert respuesta.status_code == 302
    assert respuesta["Location"].endswith("?hecho=suspendida")
    assert sancion.tipo == Sancion.Tipo.TEMPORAL
    assert sancion.motivo == MOTIVO
    assert sancion.aplicada_por == moderador
    assert (sancion.fin - sancion.inicio) == timedelta(days=7)
    assert mailoutbox[0].to == ["ana@example.com"]


def test_puede_suspender_de_forma_permanente_directamente(client, moderador, ana):
    suspender(client, ana, tipo="permanente")

    sancion = Sancion.objects.get(usuario=ana)
    assert sancion.tipo == Sancion.Tipo.PERMANENTE
    assert sancion.fin is None


def test_despues_de_suspender_muestra_la_confirmacion_y_el_boton_de_levantar(
    client, moderador, ana
):
    contenido = client.get(suspender(client, ana)["Location"]).content.decode()

    assert "La cuenta quedó suspendida." in contenido
    assert "Levantar suspensión" in contenido
    assert "Suspender cuenta" not in contenido


def test_sin_motivo_no_suspende(client, moderador, ana):
    respuesta = suspender(client, ana, motivo="   ")

    assert respuesta.status_code == 200
    assert "El motivo es obligatorio" in respuesta.content.decode()
    assert not Sancion.objects.exists()


def test_sin_tipo_no_suspende(client, moderador, ana):
    respuesta = suspender(client, ana, tipo="")

    assert "Elegí el tipo de suspensión" in respuesta.content.decode()
    assert not Sancion.objects.exists()


def test_una_cuenta_ya_suspendida_no_se_vuelve_a_suspender(client, moderador, ana):
    servicios.sancionar(ana, Sancion.Tipo.TEMPORAL, MOTIVO, moderador)

    respuesta = suspender(client, ana, tipo="permanente")

    assert "La cuenta ya tiene una sanción vigente" in respuesta.content.decode()
    assert Sancion.objects.count() == 1


def test_un_moderador_no_puede_suspender_a_un_administrador(client, moderador):
    administrador = Usuario.objects.create_superuser("root@example.com", "Root", CLAVE)

    assert "Suspender cuenta" not in ficha(client, administrador).content.decode()
    respuesta = suspender(client, administrador)

    assert "Un moderador no puede sancionar a un administrador" in respuesta.content.decode()
    assert not Sancion.objects.exists()


def test_nadie_se_suspende_a_si_mismo(client, moderador):
    assert "Suspender cuenta" not in ficha(client, moderador).content.decode()


def test_levanta_la_suspension_y_avisa_por_correo(
    client, moderador, ana, mailoutbox, django_capture_on_commit_callbacks
):
    sancion = servicios.sancionar(ana, Sancion.Tipo.PERMANENTE, MOTIVO, moderador)

    with django_capture_on_commit_callbacks(execute=True):
        respuesta = levantar(client, ana)

    sancion.refresh_from_db()
    assert respuesta["Location"].endswith("?hecho=levantada")
    assert sancion.revocada_por == moderador
    assert not servicios.esta_suspendido(ana)
    assert mailoutbox[-1].subject == "Ya podés volver a iniciar sesión en Huella Urbana"


def test_levantar_sin_suspension_vigente_no_hace_nada(client, moderador, ana):
    respuesta = levantar(client, ana)

    assert respuesta.status_code == 302
    assert "hecho" not in respuesta["Location"]


def test_un_registrado_no_puede_suspender_ni_levantar(client, ana):
    beto = crear("beto@example.com", "Beto")
    client.force_login(ana, backend=BACKEND_MODELO)

    assert suspender(client, beto).status_code == 404
    assert levantar(client, beto).status_code == 404
    assert not Sancion.objects.exists()


def test_suspender_y_levantar_solo_aceptan_post(client, moderador, ana):
    assert client.get(reverse("cuentas:moderacion_suspender", args=[ana.pk])).status_code == 405
    assert client.get(reverse("cuentas:moderacion_levantar", args=[ana.pk])).status_code == 405
