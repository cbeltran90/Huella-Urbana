import importlib
import os

import pytest
from django.apps import apps as registro
from django.contrib.admin.sites import site
from django.contrib.gis.geos import Point
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol
from apps.denuncias import servicios as denuncias
from apps.denuncias.models import DenunciaMaltrato
from apps.imagenes import servicios
from apps.imagenes.models import Fotografia

from .conftest import crear_imagen

pytestmark = pytest.mark.django_db

BACKEND = "django.contrib.auth.backends.ModelBackend"
PUNTO = Point(-68.3, -54.8, srid=4326)


@pytest.fixture
def moderadora(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com",
        "Moderadora",
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=Rol.MODERADOR,
    )


@pytest.fixture
def denuncia(ana):
    return denuncias.crear_denuncia(
        ana, descripcion="Perro atado", punto=PUNTO, archivos=[crear_imagen()]
    )


@pytest.fixture
def foto_privada(denuncia):
    return denuncia.fotografias.get()


def entrar(client, usuario):
    client.force_login(usuario, backend=BACKEND)


def test_las_fotos_de_una_denuncia_se_guardan_en_la_carpeta_privada(foto_privada):
    assert foto_privada.archivo.startswith("privadas/")
    assert os.path.exists(default_storage.path(foto_privada.archivo))


def test_las_demas_fotos_siguen_en_la_carpeta_publica(ana, vision_falsa):
    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=ana)

    assert foto.archivo.startswith("fotos/")


def test_el_autor_recibe_la_foto_con_el_archivo_para_caddy(client, ana, foto_privada):
    entrar(client, ana)

    respuesta = client.get(reverse("imagenes:privada", args=[foto_privada.pk]))

    assert respuesta.status_code == 200
    assert respuesta["X-Accel-Redirect"] == f"/media/{foto_privada.archivo}"
    assert respuesta["Cache-Control"] == "private, no-store"
    assert respuesta.content == b""


def test_un_moderador_tambien_la_ve(client, moderadora, foto_privada):
    entrar(client, moderadora)

    respuesta = client.get(reverse("imagenes:privada", args=[foto_privada.pk]))

    assert respuesta.status_code == 200
    assert "X-Accel-Redirect" in respuesta


def test_otra_persona_recibe_404_y_no_el_archivo(client, beto, foto_privada):
    entrar(client, beto)

    respuesta = client.get(reverse("imagenes:privada", args=[foto_privada.pk]))

    assert respuesta.status_code == 404
    assert "X-Accel-Redirect" not in respuesta


def test_un_visitante_va_al_ingreso(client, foto_privada):
    respuesta = client.get(reverse("imagenes:privada", args=[foto_privada.pk]))

    assert respuesta.status_code == 302
    assert "X-Accel-Redirect" not in respuesta


def test_una_foto_que_no_es_de_una_denuncia_no_se_sirve_por_aca(client, ana, vision_falsa):
    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=ana)
    entrar(client, ana)

    respuesta = client.get(reverse("imagenes:privada", args=[foto.pk]))

    assert respuesta.status_code == 404


def test_una_foto_que_no_existe_da_404(client, ana):
    entrar(client, ana)

    assert client.get(reverse("imagenes:privada", args=[9999])).status_code == 404


def test_sin_caddy_django_entrega_el_archivo(client, settings, ana, foto_privada):
    settings.FOTOS_PRIVADAS_CON_CADDY = False
    entrar(client, ana)

    respuesta = client.get(reverse("imagenes:privada", args=[foto_privada.pk]))

    assert respuesta.status_code == 200
    assert "X-Accel-Redirect" not in respuesta
    assert respuesta["Cache-Control"] == "private, no-store"
    assert respuesta["Content-Type"] == "image/jpeg"
    assert b"".join(respuesta.streaming_content).startswith(b"\xff\xd8")


def test_sin_caddy_un_archivo_que_falta_da_404(client, settings, ana, foto_privada):
    settings.FOTOS_PRIVADAS_CON_CADDY = False
    default_storage.delete(foto_privada.archivo)
    entrar(client, ana)

    respuesta = client.get(reverse("imagenes:privada", args=[foto_privada.pk]))

    assert respuesta.status_code == 404


def test_la_denuncia_muestra_sus_fotos_con_la_direccion_privada(client, ana, foto_privada):
    entrar(client, ana)

    contenido = client.get(reverse("denuncias:detalle", args=[foto_privada.denuncia_id]))
    contenido = contenido.content.decode()

    assert reverse("imagenes:privada", args=[foto_privada.pk]) in contenido
    assert foto_privada.archivo not in contenido


def test_la_vista_previa_del_admin_usa_la_direccion_privada(foto_privada):
    admin = site._registry[Fotografia]

    html = str(admin.vista_previa(foto_privada))

    assert reverse("imagenes:privada", args=[foto_privada.pk]) in html


def test_la_vista_previa_del_admin_de_una_foto_publica_usa_media(ana, vision_falsa):
    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=ana)
    admin = site._registry[Fotografia]

    html = str(admin.vista_previa(foto))

    assert f"/media/{foto.archivo}" in html


def migracion():
    modulo = importlib.import_module("apps.imagenes.migrations.0005_fotos_de_denuncias_privadas")
    return modulo.mover_a_privadas


def foto_vieja(denuncia, nombre="fotos/2026/12/vieja.jpg"):
    ruta = default_storage.save(nombre, ContentFile(b"\xff\xd8vieja"))
    return Fotografia.objects.create(archivo=ruta, hash_sha256="b" * 64, denuncia=denuncia)


def test_la_migracion_mueve_las_fotos_viejas_de_denuncias(denuncia):
    vieja = foto_vieja(denuncia)
    anterior = vieja.archivo

    migracion()(registro, None)

    vieja.refresh_from_db()
    assert vieja.archivo == "privadas/2026/12/vieja.jpg"
    assert default_storage.open(vieja.archivo).read() == b"\xff\xd8vieja"
    assert not default_storage.exists(anterior)


def test_la_migracion_se_puede_repetir_sin_cambios(denuncia):
    vieja = foto_vieja(denuncia)
    migracion()(registro, None)
    vieja.refresh_from_db()
    ruta = vieja.archivo

    migracion()(registro, None)

    vieja.refresh_from_db()
    assert vieja.archivo == ruta
    assert default_storage.exists(ruta)


def test_la_migracion_no_toca_las_fotos_publicas(ana, vision_falsa):
    foto = servicios.registrar_fotografia(archivo=crear_imagen(), autor=ana)
    ruta = foto.archivo

    migracion()(registro, None)

    foto.refresh_from_db()
    assert foto.archivo == ruta


def test_la_migracion_deja_como_estaba_una_foto_cuyo_archivo_falta(denuncia):
    perdida = Fotografia.objects.create(
        archivo="fotos/2026/12/perdida.jpg", hash_sha256="c" * 64, denuncia=denuncia
    )

    migracion()(registro, None)

    perdida.refresh_from_db()
    assert perdida.archivo == "fotos/2026/12/perdida.jpg"


def test_al_eliminar_la_denuncia_se_borra_el_archivo_privado(foto_privada):
    ruta = default_storage.path(foto_privada.archivo)
    assert os.path.exists(ruta)

    DenunciaMaltrato.objects.filter(pk=foto_privada.denuncia_id).delete()

    assert not os.path.exists(ruta)


def test_la_direccion_de_la_vista():
    assert reverse("imagenes:privada", args=[7]) == "/imagenes/privada/7/"
