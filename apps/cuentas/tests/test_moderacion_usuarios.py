from datetime import timedelta

import pytest
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from apps.cuentas import moderacion
from apps.cuentas.models import EstadoCuenta, Rol, Sancion, Usuario

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"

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
    return crear("ana.perez@example.com", "AnaP")


@pytest.fixture
def beto():
    return crear("beto@example.com", "Beto")


def sancion(usuario, aplicada_por, **campos):
    datos = {
        "usuario": usuario,
        "email_hash": usuario.email_hash,
        "tipo": Sancion.Tipo.TEMPORAL,
        "motivo": "Insultos en una publicación",
        "fin": timezone.now() + timedelta(days=7),
        "aplicada_por": aplicada_por,
    }
    datos.update(campos)
    return Sancion.objects.create(**datos)


def buscar(client, texto):
    return client.get(reverse("cuentas:moderacion_usuarios"), {"q": texto})


def ficha(client, usuario):
    return client.get(reverse("cuentas:moderacion_usuario", args=[usuario.pk]))


def test_un_visitante_va_al_ingreso(client, ana):
    respuesta = client.get(reverse("cuentas:moderacion_usuarios"))

    assert respuesta.status_code == 302
    assert reverse("cuentas:login") in respuesta["Location"]


def test_un_registrado_no_entra(client, ana, beto):
    client.force_login(ana, backend=BACKEND_MODELO)

    assert client.get(reverse("cuentas:moderacion_usuarios")).status_code == 404
    assert ficha(client, beto).status_code == 404


def test_un_administrador_entra(client, ana):
    administrador = Usuario.objects.create_superuser("root@example.com", "Root", CLAVE)
    client.force_login(administrador, backend=BACKEND_MODELO)

    assert buscar(client, "ana").status_code == 200


def test_busca_por_parte_del_correo(client, moderador, ana, beto):
    contenido = buscar(client, "  PEREZ@ ").content.decode()

    assert "ana.perez@example.com" in contenido
    assert "beto@example.com" not in contenido


def test_busca_por_nombre_sin_importar_mayusculas(client, moderador, ana, beto):
    contenido = buscar(client, "bet").content.decode()

    assert "beto@example.com" in contenido
    assert "ana.perez@example.com" not in contenido


def test_sin_texto_no_lista_cuentas(client, moderador, ana):
    contenido = client.get(reverse("cuentas:moderacion_usuarios")).content.decode()

    assert "ana.perez@example.com" not in contenido
    assert "No encontramos cuentas" not in contenido


def test_avisa_si_no_hay_resultados(client, moderador, ana):
    assert "No encontramos cuentas para «zzz»" in buscar(client, "zzz").content.decode()


def test_marca_las_cuentas_suspendidas(client, moderador, ana, beto):
    sancion(ana, moderador)

    contenido = buscar(client, "example.com").content.decode()

    assert contenido.count("Suspendida") == 1


def test_no_muestra_cuentas_eliminadas(client, moderador, ana):
    Usuario.objects.filter(pk=ana.pk).update(estado_cuenta=EstadoCuenta.ELIMINADA)

    assert "ana.perez@example.com" not in buscar(client, "ana").content.decode()
    assert ficha(client, ana).status_code == 404


def test_avisa_si_hay_mas_resultados_que_el_limite(client, moderador, ana, beto, monkeypatch):
    monkeypatch.setattr(moderacion, "LIMITE_RESULTADOS", 1)

    assert "Hay más resultados" in buscar(client, "example.com").content.decode()


def test_el_historial_muestra_cada_sancion_y_su_estado(client, moderador, ana):
    ahora = timezone.now()
    sancion(
        ana,
        moderador,
        motivo="Spam",
        inicio=ahora - timedelta(days=30),
        fin=ahora - timedelta(days=23),
    )
    sancion(
        ana,
        moderador,
        motivo="Publicación falsa",
        inicio=ahora - timedelta(days=10),
        revocada_en=ahora - timedelta(days=9),
        revocada_por=moderador,
    )
    sancion(ana, moderador, motivo="Insultos", tipo=Sancion.Tipo.PERMANENTE, fin=None)

    contenido = ficha(client, ana).content.decode()

    assert "Motivo: Spam" in contenido
    assert "Motivo: Publicación falsa" in contenido
    assert "Motivo: Insultos" in contenido
    assert "Vencida" in contenido
    assert "La levantó Moderadora" in contenido
    assert "Vigente" in contenido
    assert "Suspendida de forma permanente." in contenido


def test_incluye_sanciones_de_una_cuenta_anterior_con_el_mismo_correo(client, moderador, ana):
    Sancion.objects.create(
        usuario=None,
        email_hash=ana.email_hash,
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Sanción de la cuenta anterior",
        inicio=timezone.now() - timedelta(days=60),
        fin=timezone.now() - timedelta(days=53),
    )

    contenido = ficha(client, ana).content.decode()

    assert "Motivo: Sanción de la cuenta anterior" in contenido
    assert "En una cuenta anterior con el mismo correo." in contenido


def test_una_cuenta_sin_sanciones_lo_dice(client, moderador, ana):
    assert "Esta cuenta no tiene sanciones." in ficha(client, ana).content.decode()


def menu(rf, usuario):
    request = rf.get("/")
    request.user = usuario
    return render_to_string("componentes/_nav.html", request=request)


def test_el_menu_ofrece_sanciones_a_moderadores(rf, moderador):
    assert reverse("cuentas:moderacion_usuarios") in menu(rf, moderador)


def test_el_menu_no_ofrece_sanciones_a_un_registrado(rf, ana):
    assert reverse("cuentas:moderacion_usuarios") not in menu(rf, ana)
