import pytest
from django.contrib.gis.geos import Point
from django.template.loader import render_to_string
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.publicaciones.models import Publicacion

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
PUNTO = Point(-68.30, -54.80, srid=4326)

Motivo = Fotografia.MotivoRevision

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


def cola(client):
    return client.get(reverse("imagenes:revision"))


def test_un_visitante_va_al_ingreso(client):
    respuesta = cola(client)

    assert respuesta.status_code == 302
    assert reverse("cuentas:login") in respuesta["Location"]


def test_un_registrado_no_entra(client, carla):
    client.force_login(carla, backend=BACKEND_MODELO)

    assert cola(client).status_code == 404


def test_un_administrador_entra(client):
    administrador = Usuario.objects.create_superuser("root@example.com", "Root", CLAVE)
    client.force_login(administrador, backend=BACKEND_MODELO)

    assert cola(client).status_code == 200


def test_muestra_solo_las_fotos_marcadas(client, moderador):
    marcada = foto(Motivo.DUPLICADA)
    aprobada = foto(motivo="")

    fotos = [item["foto"] for item in cola(client).context["fotos"]]

    assert fotos == [marcada]
    assert aprobada not in fotos


def test_muestra_las_publicaciones_vigentes_de_la_ficha(client, moderador, carla, ficha):
    foto(ficha=ficha, subida_por=carla)
    hallazgo = publicar(carla, ficha=ficha)
    eliminada = publicar(
        carla, tipo=Publicacion.Tipo.ADOPCION, ficha=ficha, estado=Publicacion.Estado.ELIMINADA
    )

    respuesta = cola(client)

    assert respuesta.context["fotos"][0]["publicaciones"] == [hallazgo]
    contenido = respuesta.content.decode()
    assert reverse("fichas:detalle", args=[ficha.pk]) in contenido
    assert reverse("publicaciones:detalle", args=[hallazgo.pk]) in contenido
    assert reverse("publicaciones:detalle", args=[eliminada.pk]) not in contenido


def test_la_foto_propia_de_un_avistamiento_aparece_en_su_publicacion(client, moderador, carla):
    avistamiento = publicar(carla, tipo=Publicacion.Tipo.PELIGROSO)
    foto(publicacion=avistamiento, subida_por=carla)

    assert cola(client).context["fotos"][0]["publicaciones"] == [avistamiento]


def test_enlaza_a_quien_la_subio_para_sancionarlo(client, moderador, carla):
    foto(subida_por=carla)

    contenido = cola(client).content.decode()

    assert reverse("cuentas:moderacion_usuario", args=[carla.pk]) in contenido


def test_sin_quien_la_subio_no_ofrece_sancionar(client, moderador):
    foto()

    assert "No se sabe quién la subió." in cola(client).content.decode()


def test_sin_fotos_marcadas_lo_dice(client, moderador):
    assert "No hay imágenes para revisar." in cola(client).content.decode()


def menu(rf, usuario):
    request = rf.get("/")
    request.user = usuario
    return render_to_string("componentes/_nav.html", request=request)


def test_el_menu_ofrece_la_revision_a_moderadores(rf, moderador):
    assert reverse("imagenes:revision") in menu(rf, moderador)


def test_el_menu_no_ofrece_la_revision_a_un_registrado(rf, carla):
    assert reverse("imagenes:revision") not in menu(rf, carla)
