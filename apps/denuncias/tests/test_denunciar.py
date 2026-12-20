from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from django.contrib.gis.geos import Point
from django.core.files.uploadedfile import SimpleUploadedFile
from django.template.loader import render_to_string
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.denuncias import servicios
from apps.denuncias.models import DenunciaMaltrato
from apps.imagenes.models import Fotografia
from apps.imagenes.tests.conftest import crear_imagen

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
LAT, LNG = -54.801234, -68.302345

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_temporal(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


@pytest.fixture
def ana(client):
    usuario = crear("ana@example.com", "Ana")
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


def datos(**cambios):
    base = {
        "descripcion": "Perro atado al sol, sin agua",
        "latitud": LAT,
        "longitud": LNG,
        "fotos": [crear_imagen()],
    }
    base.update(cambios)
    return base


def denunciar(client, **cambios):
    return client.post(reverse("denuncias:denunciar"), datos(**cambios))


def test_un_visitante_va_al_ingreso(client):
    respuesta = client.get(reverse("denuncias:denunciar"))

    assert respuesta.status_code == 302
    assert reverse("cuentas:login") in respuesta["Location"]


def test_muestra_el_formulario(client, ana):
    assert client.get(reverse("denuncias:denunciar")).status_code == 200


def test_guarda_la_denuncia_sin_enviar_con_sus_fotos(client, ana):
    respuesta = denunciar(client, fotos=[crear_imagen(), crear_imagen(lado=300)])

    denuncia = DenunciaMaltrato.objects.get()
    assert respuesta["Location"] == reverse("denuncias:detalle", args=[denuncia.pk])
    assert denuncia.usuario == ana
    assert denuncia.descripcion == "Perro atado al sol, sin agua"
    assert denuncia.ubicacion.y == pytest.approx(LAT)
    assert denuncia.envio_declarado is False
    assert denuncia.canal == ""
    fotos = list(denuncia.fotografias.all())
    assert len(fotos) == 2
    assert all(foto.motivo_revision == "" and foto.subida_por == ana for foto in fotos)


def test_rechaza_el_texto_ofensivo(client, ana):
    respuesta = denunciar(client, descripcion="El dueño es un pelotudo")

    assert "Texto ofensivo" in respuesta.content.decode()
    assert not DenunciaMaltrato.objects.exists()


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"descripcion": ""}, "Contá qué pasa"),
        ({"latitud": "", "longitud": ""}, "Marcá en el mapa dónde pasa"),
        ({"fotos": []}, "Subí al menos una foto"),
        ({"fotos": [crear_imagen() for _ in range(6)]}, "Podés subir hasta 5 fotos"),
    ],
)
def test_pide_los_datos_que_faltan(client, ana, cambios, mensaje):
    respuesta = denunciar(client, **cambios)

    assert mensaje in respuesta.content.decode()
    assert not DenunciaMaltrato.objects.exists()


def test_una_foto_invalida_no_deja_nada_guardado(client, ana):
    no_es_imagen = SimpleUploadedFile("foto.jpg", b"no es una imagen", content_type="image/jpeg")

    respuesta = denunciar(client, fotos=[crear_imagen(), no_es_imagen])

    assert respuesta.status_code == 200
    assert not DenunciaMaltrato.objects.exists()
    assert not Fotografia.objects.exists()


def crear_denuncia(usuario):
    return servicios.crear_denuncia(
        usuario,
        descripcion="Gato encerrado en un balcón",
        punto=Point(LNG, LAT, srid=4326),
        archivos=[crear_imagen()],
    )


def detalle(client, denuncia):
    return client.get(reverse("denuncias:detalle", args=[denuncia.pk]))


def test_el_autor_ve_su_denuncia_y_los_canales(client, ana):
    denuncia = crear_denuncia(ana)

    contenido = detalle(client, denuncia).content.decode()

    assert "Gato encerrado en un balcón" in contenido
    assert "Las fotos no se envían solas" in contenido
    assert "Enviar al Centro de Atención Vecinal" in contenido


def test_otro_usuario_no_la_ve(client, ana):
    denuncia = crear_denuncia(ana)
    client.force_login(crear("beto@example.com", "Beto"), backend=BACKEND_MODELO)

    assert detalle(client, denuncia).status_code == 404


def test_un_moderador_la_ve_sin_los_canales(client, ana):
    denuncia = crear_denuncia(ana)
    client.force_login(crear("mod@example.com", "Mod", Rol.MODERADOR), backend=BACKEND_MODELO)

    respuesta = detalle(client, denuncia)

    assert respuesta.status_code == 200
    assert "Gato encerrado en un balcón" in respuesta.content.decode()
    assert "Enviar al Centro de Atención Vecinal" not in respuesta.content.decode()


def test_el_texto_para_el_cav_tiene_fecha_ubicacion_y_descripcion(ana):
    denuncia = crear_denuncia(ana)
    denuncia.fecha = datetime(2026, 12, 20, 2, 0, tzinfo=ZoneInfo("UTC"))

    texto = servicios.texto_para_el_cav(denuncia)

    assert texto.startswith("Denuncia de maltrato animal (19/12/2026)")
    assert f"mlat={LAT:.6f}&mlon={LNG:.6f}" in texto
    assert texto.endswith("Gato encerrado en un balcón")


def test_el_menu_publicar_ofrece_denunciar(rf, ana):
    request = rf.get("/")
    request.user = ana

    assert reverse("denuncias:denunciar") in render_to_string(
        "componentes/_nav.html", request=request
    )
