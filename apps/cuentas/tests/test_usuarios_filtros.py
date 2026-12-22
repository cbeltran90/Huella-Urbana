from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import EstadoCuenta, Rol, Sancion, Usuario
from apps.transito.models import PerfilTransito

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO, estado=EstadoCuenta.ACTIVA):
    return Usuario.objects.create_user(email, nombre, CLAVE, estado_cuenta=estado, rol=rol)


def hacer_hogar(usuario, activo=True):
    PerfilTransito.objects.create(
        usuario=usuario,
        especies_aceptadas="perro",
        tamano_maximo="grande",
        duracion_maxima_dias=30,
        cupo_declarado=1,
        activo=activo,
    )


@pytest.fixture
def moderador(client):
    usuario = crear("mod@example.com", "Moderadora", Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def cuentas(moderador):
    ana = crear("ana@example.com", "Ana")
    beto = crear("beto@example.com", "Beto", estado=EstadoCuenta.PENDIENTE)
    lucia = crear("lucia@example.com", "Lucia")
    hacer_hogar(lucia)
    tomas = crear("tomas@example.com", "Tomas")
    hacer_hogar(tomas, activo=False)
    Sancion.objects.create(
        usuario=ana,
        email_hash=ana.email_hash,
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Prueba",
        fin=timezone.now() + timedelta(days=7),
        aplicada_por=moderador,
    )
    return {"ana": ana, "beto": beto, "lucia": lucia, "tomas": tomas, "mod": moderador}


def listar(client, **filtros):
    respuesta = client.get(reverse("panel:usuarios"), filtros)
    return [cuenta.nombre_usuario for cuenta in respuesta.context["usuarios"]]


def test_sin_filtros_lista_todas_por_nombre(client, cuentas):
    assert listar(client) == ["Ana", "Beto", "Lucia", "Moderadora", "Tomas"]


def test_filtra_por_rol(client, cuentas):
    assert listar(client, rol=Rol.MODERADOR) == ["Moderadora"]


def test_filtra_por_estado(client, cuentas):
    assert listar(client, estado=EstadoCuenta.PENDIENTE) == ["Beto"]


def test_filtra_los_hogares_de_transito_activos(client, cuentas):
    assert listar(client, hogar="on") == ["Lucia"]


def test_filtra_las_suspendidas(client, cuentas):
    assert listar(client, suspendidas="on") == ["Ana"]


def test_combina_texto_y_filtros(client, cuentas):
    assert listar(client, q="a", rol=Rol.REGISTRADO, suspendidas="on") == ["Ana"]


def test_un_filtro_que_no_existe_se_ignora(client, cuentas):
    assert listar(client, rol="inventado") == ["Ana", "Beto", "Lucia", "Moderadora", "Tomas"]


def test_marca_los_hogares_de_transito(client, cuentas):
    contenido = client.get(reverse("panel:usuarios")).content.decode()

    assert contenido.count("Hogar de tránsito</span>") == 1


def test_el_detalle_muestra_los_datos_de_la_cuenta(client, cuentas):
    respuesta = client.get(reverse("panel:usuario", args=[cuentas["lucia"].pk]))

    contenido = respuesta.content.decode()
    assert "Datos de la cuenta" in contenido
    assert respuesta.context["es_hogar"] is True
    assert timezone.localtime(cuentas["lucia"].fecha_registro).strftime("%d/%m/%Y") in contenido
    assert "Nunca" in contenido
