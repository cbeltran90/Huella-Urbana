from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import EstadoCuenta, Rol, Sancion, Usuario
from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.moderacion.models import ReporteModeracion, SugerenciaFusion
from apps.panel import resumen
from apps.publicaciones import avistamientos
from apps.publicaciones.models import Publicacion

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
PUNTO = Point(-68.30, -54.80, srid=4326)

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


def publicar(autor, tipo=Publicacion.Tipo.HALLAZGO, **campos):
    return Publicacion.objects.create(tipo=tipo, autor=autor, ubicacion=PUNTO, **campos)


def suspender(usuario):
    Sancion.objects.create(
        usuario=usuario,
        email_hash=usuario.email_hash,
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Prueba",
        fin=timezone.now() + timedelta(days=7),
    )


def por_titulo():
    return {contador["titulo"]: contador["cantidad"] for contador in resumen.contadores()}


def test_sin_nada_pendiente_todo_en_cero():
    assert set(por_titulo().values()) == {0}


def test_cuenta_solo_lo_pendiente_de_cada_seccion():
    ana = crear("ana@example.com", "Ana")
    beto = crear("beto@example.com", "Beto")
    publicacion = publicar(ana)
    ReporteModeracion.objects.create(publicacion=publicacion, reportante=beto, motivo="otro")
    ReporteModeracion.objects.create(
        publicacion=publicacion,
        reportante=ana,
        motivo="otro",
        estado=ReporteModeracion.Estado.DESCARTADO,
    )
    primera = FichaAnimal.objects.create(nombre="Toto", especie="perro")
    segunda = FichaAnimal.objects.create(nombre="Toto", especie="perro")
    SugerenciaFusion.objects.create(ficha_a=primera, ficha_b=segunda)
    Fotografia.objects.create(
        archivo="fotos/x.jpg", hash_sha256="a" * 64, motivo_revision="sin_animal"
    )
    Fotografia.objects.create(archivo="fotos/y.jpg", hash_sha256="b" * 64)
    suspender(beto)
    FichaAnimal.objects.create(
        nombre="Luna", especie="gato", estado=FichaAnimal.Estado.EN_ADOPCION, cuidador=beto
    )
    publicar(ana, tipo=Publicacion.Tipo.SILVESTRE)
    publicar(ana, tipo=Publicacion.Tipo.SILVESTRE, estado=Publicacion.Estado.RESUELTA)

    assert por_titulo() == {
        "Reportes pendientes": 1,
        "Fusiones sugeridas": 1,
        "Imágenes para revisar": 1,
        "Sanciones vigentes": 1,
        "Fichas de cuentas suspendidas": 1,
        "Avistamientos de fauna silvestre": 1,
    }


def test_la_fauna_silvestre_vencida_no_cuenta_como_pendiente():
    ana = crear("ana@example.com", "Ana")
    publicar(ana, tipo=Publicacion.Tipo.SILVESTRE)
    publicar(
        ana,
        tipo=Publicacion.Tipo.SILVESTRE,
        fecha=avistamientos.limite_de_vigencia() - timedelta(days=1),
    )

    assert por_titulo()["Avistamientos de fauna silvestre"] == 1


def test_la_portada_muestra_cada_contador_con_su_enlace(client):
    client.force_login(crear("mod@example.com", "Mod", Rol.MODERADOR), backend=BACKEND_MODELO)

    contenido = client.get(reverse("panel:inicio")).content.decode()

    for contador in resumen.contadores():
        assert contador["titulo"] in contenido
        assert f'href="{contador["url"]}"' in contenido
