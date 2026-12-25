from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.denuncias.forms import MENSAJE_RANGO_INVALIDO
from apps.denuncias.models import DenunciaMaltrato
from apps.imagenes.models import Fotografia

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
PUNTO = Point(-68.3, -54.8, srid=4326)
Canal = DenunciaMaltrato.Canal

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


def denuncia(usuario, descripcion, dias_atras=0, **campos):
    return DenunciaMaltrato.objects.create(
        usuario=usuario,
        descripcion=descripcion,
        ubicacion=PUNTO,
        fecha=timezone.now() - timedelta(days=dias_atras),
        **campos,
    )


def hace(dias):
    return (timezone.localdate() - timedelta(days=dias)).isoformat()


@pytest.fixture
def moderador(client):
    usuario = crear("mod@example.com", "Moderadora", Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def denuncias():
    ana = crear("ana@example.com", "Ana")
    return {
        "vieja": denuncia(ana, "Perro atado", 20, canal=Canal.WHATSAPP, envio_declarado=True),
        "media": denuncia(ana, "Gato encerrado", 10, canal=Canal.FORMULARIO),
        "nueva": denuncia(ana, "Caballo sin agua", 1),
    }


def listar(client, **filtros):
    respuesta = client.get(reverse("panel:denuncias"), filtros)
    return [d.descripcion for d in respuesta.context["denuncias"]]


def test_sin_denuncias_lo_avisa(client, moderador):
    assert "No hay denuncias." in client.get(reverse("panel:denuncias")).content.decode()


def test_lista_de_la_mas_nueva_a_la_mas_vieja(client, moderador, denuncias):
    assert listar(client) == ["Caballo sin agua", "Gato encerrado", "Perro atado"]


def test_filtra_por_rango_de_fechas(client, moderador, denuncias):
    assert listar(client, desde=hace(15), hasta=hace(5)) == ["Gato encerrado"]
    assert listar(client, desde=hace(5)) == ["Caballo sin agua"]
    assert listar(client, hasta=hace(15)) == ["Perro atado"]


def test_un_rango_invertido_se_avisa_y_no_filtra(client, moderador, denuncias):
    respuesta = client.get(reverse("panel:denuncias"), {"desde": hace(1), "hasta": hace(20)})

    assert MENSAJE_RANGO_INVALIDO in respuesta.content.decode()
    assert len(respuesta.context["denuncias"]) == 3


@pytest.mark.parametrize(
    ("envio", "esperadas"),
    [
        ("declaradas", ["Perro atado"]),
        ("sin_declarar", ["Caballo sin agua", "Gato encerrado"]),
        ("sin_canal", ["Caballo sin agua"]),
        ("inventado", ["Caballo sin agua", "Gato encerrado", "Perro atado"]),
    ],
)
def test_filtra_por_estado_de_envio(client, moderador, denuncias, envio, esperadas):
    assert listar(client, envio=envio) == esperadas


def test_combina_fecha_y_estado_de_envio(client, moderador, denuncias):
    assert listar(client, desde=hace(15), envio="sin_declarar") == [
        "Caballo sin agua",
        "Gato encerrado",
    ]


def test_sin_resultados_con_filtros_lo_dice(client, moderador, denuncias):
    respuesta = client.get(reverse("panel:denuncias"), {"desde": hace(0), "envio": "declaradas"})

    assert "No hay denuncias que coincidan con los filtros." in respuesta.content.decode()


def test_muestra_los_datos_del_caso_de_uso(client, moderador, denuncias):
    denuncias["vieja"].codigo_seguimiento = "CAV-123"
    denuncias["vieja"].save()
    foto = Fotografia.objects.create(
        archivo="fotos/maltrato.jpg", hash_sha256="a" * 64, denuncia=denuncias["vieja"]
    )

    contenido = client.get(reverse("panel:denuncias")).content.decode()

    assert "Perro atado" in contenido
    assert "openstreetmap.org/?mlat=-54.800000&mlon=-68.300000" in contenido
    assert reverse("imagenes:privada", args=[foto.pk]) in contenido
    assert "Canal: WhatsApp" in contenido
    assert "Enviada al CAV" in contenido
    assert "CAV-123" in contenido
    assert "Canal: sin elegir" in contenido


def test_no_muestra_al_autor(client, moderador, denuncias):
    contenido = client.get(reverse("panel:denuncias")).content.decode()

    assert "ana@example.com" not in contenido
    assert reverse("panel:usuario", args=[denuncias["vieja"].usuario_id]) not in contenido


def test_muestra_las_de_cuentas_eliminadas(client, moderador):
    DenunciaMaltrato.objects.create(usuario=None, canal=Canal.WHATSAPP, envio_declarado=True)

    contenido = client.get(reverse("panel:denuncias")).content.decode()

    assert "La cuenta del autor se eliminó" in contenido


def test_enlaza_al_detalle(client, moderador, denuncias):
    contenido = client.get(reverse("panel:denuncias")).content.decode()

    assert f'href="{reverse("denuncias:detalle", args=[denuncias["nueva"].pk])}"' in contenido


def test_un_registrado_no_entra(client):
    client.force_login(crear("carla@example.com", "Carla"), backend=BACKEND_MODELO)

    assert client.get(reverse("panel:denuncias")).status_code == 404
