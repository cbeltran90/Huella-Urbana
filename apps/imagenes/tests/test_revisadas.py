import pytest
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.fichas.models import FichaAnimal
from apps.imagenes import views
from apps.imagenes.models import Fotografia

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"

Motivo = Fotografia.MotivoRevision

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


def foto(motivo="", **campos):
    return Fotografia.objects.create(
        archivo="fotos/x.jpg", hash_sha256="a" * 64, motivo_revision=motivo, **campos
    )


@pytest.fixture
def moderador(client):
    usuario = crear("mod@example.com", "Moderadora", Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


def ver_revisadas(client):
    return client.get(reverse("panel:imagenes"), {"ver": "revisadas"})


def test_muestra_solo_las_aprobadas_de_la_mas_nueva_a_la_mas_vieja(client, moderador):
    vieja = foto(revisada_por=moderador)
    foto(Motivo.SIN_ANIMAL)
    foto()
    nueva = foto(revisada_por=moderador)

    respuesta = ver_revisadas(client)

    assert list(respuesta.context["revisadas"]) == [nueva, vieja]


def test_muestra_quien_la_aprobo_y_quien_la_subio(client, moderador):
    carla = crear("carla@example.com", "Carla")
    ficha = FichaAnimal.objects.create(nombre="Bruno", especie="perro")
    foto(revisada_por=moderador, subida_por=carla, ficha=ficha)

    contenido = ver_revisadas(client).content.decode()

    assert "Aprobada por Moderadora" in contenido
    assert f'href="{reverse("panel:usuario", args=[carla.pk])}"' in contenido
    assert f'href="{reverse("fichas:detalle", args=[ficha.pk])}"' in contenido


def test_sin_revisadas_lo_avisa(client, moderador):
    foto(Motivo.DUPLICADA)

    assert "Todavía no hay fotos revisadas." in ver_revisadas(client).content.decode()


def test_avisa_si_hay_mas_de_las_que_muestra(client, moderador, monkeypatch):
    monkeypatch.setattr(views, "LIMITE_REVISADAS", 1)
    foto(revisada_por=moderador)
    foto(revisada_por=moderador)

    respuesta = ver_revisadas(client)

    assert len(respuesta.context["revisadas"]) == 1
    assert respuesta.context["hay_mas"] is True


def test_sin_parametro_muestra_la_cola_de_pendientes(client, moderador):
    marcada = foto(Motivo.SIN_ANIMAL)
    foto(revisada_por=moderador)

    respuesta = client.get(reverse("panel:imagenes"))

    assert [item["foto"] for item in respuesta.context["fotos"]] == [marcada]


def test_las_dos_vistas_se_enlazan_entre_si(client, moderador):
    cola = client.get(reverse("panel:imagenes")).content.decode()
    revisadas = ver_revisadas(client).content.decode()

    assert f'href="{reverse("panel:imagenes")}?ver=revisadas"' in cola
    assert f'href="{reverse("panel:imagenes")}"' in revisadas


def test_un_registrado_no_las_ve(client):
    client.force_login(crear("ana@example.com", "Ana"), backend=BACKEND_MODELO)

    assert ver_revisadas(client).status_code == 404
