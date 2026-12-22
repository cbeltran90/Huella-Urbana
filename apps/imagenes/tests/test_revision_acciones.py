import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.gis.geos import Point
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.fichas.models import FichaAnimal
from apps.imagenes import moderacion
from apps.imagenes.models import Fotografia
from apps.publicaciones.models import Publicacion

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
PUNTO = Point(-68.30, -54.80, srid=4326)

Motivo = Fotografia.MotivoRevision
Estado = Publicacion.Estado

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


def foto(motivo=Motivo.SIN_ANIMAL, **campos):
    return Fotografia.objects.create(
        archivo="fotos/x.jpg", hash_sha256="a" * 64, motivo_revision=motivo, **campos
    )


def publicar(autor, tipo=Publicacion.Tipo.HALLAZGO, **campos):
    return Publicacion.objects.create(tipo=tipo, autor=autor, ubicacion=PUNTO, **campos)


@pytest.fixture
def moderador(client):
    usuario = crear("mod@example.com", "Moderadora", Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def carla():
    return crear("carla@example.com", "Carla")


@pytest.fixture
def ficha():
    return FichaAnimal.objects.create(nombre="Bruno", especie="perro")


def resolver(client, fotografia, accion):
    return client.post(reverse("panel:resolver_imagen", args=[fotografia.pk]), {"accion": accion})


def test_aprobar_la_deja_visible_y_anota_quien_la_reviso(client, moderador):
    marcada = foto()

    respuesta = resolver(client, marcada, "aprobar")

    marcada.refresh_from_db()
    assert respuesta["Location"].endswith("?hecho=aprobar")
    assert marcada.motivo_revision == ""
    assert marcada.revisada_por == moderador


def test_quitar_borra_la_foto_y_la_publicacion_sigue(client, moderador, carla, ficha):
    foto(motivo="", ficha=ficha)
    marcada = foto(ficha=ficha, subida_por=carla)
    hallazgo = publicar(carla, ficha=ficha)

    respuesta = resolver(client, marcada, "quitar")

    hallazgo.refresh_from_db()
    assert respuesta["Location"].endswith("?hecho=quitar")
    assert not Fotografia.objects.filter(pk=marcada.pk).exists()
    assert hallazgo.estado == Estado.VIGENTE
    assert LogEntry.objects.filter(change_message__startswith="Fotografía quitada").exists()


def test_no_quita_la_unica_foto_de_un_hallazgo_vigente(client, moderador, carla, ficha):
    marcada = foto(ficha=ficha)
    publicar(carla, ficha=ficha)

    respuesta = resolver(client, marcada, "quitar")

    assert respuesta.status_code == 200
    assert "es la única foto de una publicación vigente" in respuesta.content.decode()
    assert Fotografia.objects.filter(pk=marcada.pk).exists()
    assert not LogEntry.objects.exists()


def test_quita_la_foto_propia_de_un_avistamiento(client, moderador, carla):
    avistamiento = publicar(carla, tipo=Publicacion.Tipo.PELIGROSO)
    marcada = foto(publicacion=avistamiento)

    resolver(client, marcada, "quitar")

    avistamiento.refresh_from_db()
    assert not Fotografia.objects.filter(pk=marcada.pk).exists()
    assert avistamiento.estado == Estado.VIGENTE


def test_eliminar_da_de_baja_las_publicaciones_vigentes_y_borra_la_foto(
    client, moderador, carla, ficha
):
    marcada = foto(ficha=ficha)
    hallazgo = publicar(carla, ficha=ficha)
    adopcion = publicar(carla, tipo=Publicacion.Tipo.ADOPCION, ficha=ficha)
    resuelta = publicar(carla, tipo=Publicacion.Tipo.EXTRAVIO, ficha=ficha, estado=Estado.RESUELTA)

    respuesta = resolver(client, marcada, "eliminar")

    assert respuesta["Location"].endswith("?hecho=eliminar")
    for publicacion in (hallazgo, adopcion):
        publicacion.refresh_from_db()
        assert publicacion.estado == Estado.ELIMINADA
        assert publicacion.fecha_eliminacion is not None
    resuelta.refresh_from_db()
    assert resuelta.estado == Estado.RESUELTA
    assert not Fotografia.objects.filter(pk=marcada.pk).exists()


def test_no_elimina_si_la_foto_no_aparece_en_publicaciones_vigentes(client, moderador, ficha):
    marcada = foto(ficha=ficha)

    respuesta = resolver(client, marcada, "eliminar")

    assert "no aparece en ninguna publicación vigente" in respuesta.content.decode()
    assert Fotografia.objects.filter(pk=marcada.pk).exists()


def test_una_foto_ya_revisada_no_se_vuelve_a_resolver(client, moderador):
    revisada = foto(motivo="")

    for accion in ("aprobar", "quitar", "eliminar"):
        respuesta = resolver(client, revisada, accion)
        assert "Esa foto ya fue revisada." in respuesta.content.decode()

    assert Fotografia.objects.filter(pk=revisada.pk).exists()


def test_una_accion_desconocida_no_hace_nada(client, moderador):
    marcada = foto()

    respuesta = resolver(client, marcada, "otra")

    marcada.refresh_from_db()
    assert respuesta.status_code == 302
    assert marcada.motivo_revision == Motivo.SIN_ANIMAL


def test_un_registrado_no_puede_resolver(client, carla):
    marcada = foto()
    client.force_login(carla, backend=BACKEND_MODELO)

    assert resolver(client, marcada, "quitar").status_code == 404
    assert Fotografia.objects.filter(pk=marcada.pk).exists()


def test_solo_acepta_post(client, moderador):
    marcada = foto()

    assert client.get(reverse("panel:resolver_imagen", args=[marcada.pk])).status_code == 405


def test_los_servicios_exigen_un_moderador(carla, ficha):
    marcada = foto(ficha=ficha)

    with pytest.raises(PermissionError):
        moderacion.quitar_foto(marcada, carla)
    with pytest.raises(PermissionError):
        moderacion.eliminar_publicaciones(marcada, carla)
