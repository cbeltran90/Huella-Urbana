from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import Domicilio, EstadoCuenta, Rol, Sancion, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito import extension, relevo
from apps.transito.models import Alojamiento, PerfilTransito

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
PUNTO = Point(-68.3040, -54.8025, srid=4326)

pytestmark = pytest.mark.django_db


def crear_usuario(nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


@pytest.fixture
def lucia():
    hogar = crear_usuario("lucia")
    PerfilTransito.objects.create(
        usuario=hogar,
        especies_aceptadas="perro",
        tamano_maximo="grande",
        duracion_maxima_dias=30,
        cupo_declarado=2,
    )
    Domicilio.objects.create(usuario=hogar, ubicacion=PUNTO, ubicacion_desplazada=PUNTO)
    return hogar


@pytest.fixture
def moderador():
    return crear_usuario("mora", rol=Rol.MODERADOR)


@pytest.fixture
def ficha(lucia):
    toto = FichaAnimal.objects.create(
        nombre="Toto",
        especie="perro",
        tamano="mediano",
        estado=FichaAnimal.Estado.EN_TRANSITO,
        es_privada=False,
        cuidador=lucia,
    )
    Alojamiento.objects.create(
        ficha=toto,
        hogar=lucia.perfil_transito,
        fecha_fin_prevista=timezone.localdate() + timedelta(days=30),
    )
    return toto


def suspender(usuario):
    Sancion.objects.create(
        usuario=usuario,
        email_hash=usuario.email_hash,
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Prueba",
        fin=timezone.now() + timedelta(days=7),
    )


def test_con_el_hogar_activo_el_moderador_no_busca_relevo(lucia, moderador, ficha):
    assert relevo.puede_buscar_relevo(moderador, ficha) is False
    with pytest.raises(relevo.RelevoNoPermitido):
        relevo.buscar_relevo(ficha, moderador)


def test_con_el_hogar_suspendido_el_moderador_puede(lucia, moderador, ficha):
    suspender(lucia)

    assert relevo.puede_buscar_relevo(moderador, ficha) is True
    assert relevo.puede_buscar_relevo(crear_usuario("carla"), ficha) is False


def test_el_moderador_la_publica_y_el_animal_sigue_en_el_hogar(lucia, moderador, ficha):
    suspender(lucia)

    publicacion = relevo.buscar_relevo(ficha, moderador, urgente=True)

    ficha.refresh_from_db()
    publicacion.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_ADOPCION
    assert publicacion.autor == lucia  # a nombre de quien tiene al animal a cargo
    assert publicacion.etiqueta_urgente is True
    assert relevo.alojamiento_abierto(ficha) is not None


def test_el_moderador_no_extiende_el_plazo(lucia, moderador, ficha):
    suspender(lucia)

    assert extension.puede_extender(moderador, ficha) is False


def test_el_moderador_ve_el_boton_y_la_pantalla(client, lucia, moderador, ficha):
    suspender(lucia)
    client.force_login(moderador, backend=BACKEND_MODELO)

    contenido = client.get(reverse("fichas:detalle", args=[ficha.pk])).content.decode()

    assert reverse("transito:buscar_relevo", args=[ficha.pk]) in contenido
    assert client.get(reverse("transito:buscar_relevo", args=[ficha.pk])).status_code == 200
