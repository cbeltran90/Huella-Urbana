from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito.models import Alojamiento, PerfilTransito

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
HOY = timezone.localdate()

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


def hacer_hogar(usuario):
    return PerfilTransito.objects.create(
        usuario=usuario,
        especies_aceptadas="perro",
        tamano_maximo="grande",
        duracion_maxima_dias=30,
        cupo_declarado=3,
    )


def alojar(perfil, nombre, dias_atras, **campos):
    ficha = FichaAnimal.objects.create(nombre=nombre, especie="perro")
    ingreso = HOY - timedelta(days=dias_atras)
    return Alojamiento.objects.create(
        ficha=ficha,
        hogar=perfil,
        fecha_ingreso=ingreso,
        fecha_fin_prevista=ingreso + timedelta(days=30),
        **campos,
    )


@pytest.fixture
def moderador(client):
    usuario = crear("mod@example.com", "Moderadora", Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def datos():
    lucia = hacer_hogar(crear("lucia@example.com", "Lucia"))
    romina = hacer_hogar(crear("romina@example.com", "Romina"))
    alojar(lucia, "Bruno", 2)
    alojar(
        lucia,
        "Mora",
        40,
        fecha_fin_real=HOY - timedelta(days=5),
        motivo_fin=Alojamiento.MotivoFin.ADOPCION,
        extensiones=1,
    )
    alojar(
        romina,
        "Toto",
        20,
        fecha_fin_real=HOY - timedelta(days=1),
        motivo_fin=Alojamiento.MotivoFin.RELEVO,
    )
    return {"lucia": lucia, "romina": romina}


def listar(client, **filtros):
    respuesta = client.get(reverse("panel:alojamientos"), filtros)
    return [alojamiento.ficha.nombre for alojamiento in respuesta.context["alojamientos"]]


def test_lista_todos_del_ingreso_mas_reciente_al_mas_viejo(client, moderador, datos):
    assert listar(client) == ["Bruno", "Toto", "Mora"]


def test_filtra_abiertos_y_cerrados(client, moderador, datos):
    assert listar(client, estado="abiertos") == ["Bruno"]
    assert listar(client, estado="cerrados") == ["Toto", "Mora"]


def test_filtra_por_motivo_de_cierre(client, moderador, datos):
    assert listar(client, motivo=Alojamiento.MotivoFin.RELEVO) == ["Toto"]


def test_busca_por_animal_o_por_hogar(client, moderador, datos):
    assert listar(client, q="mora") == ["Mora"]
    assert listar(client, q="romina@") == ["Toto"]


def test_un_filtro_que_no_existe_muestra_todos(client, moderador, datos):
    assert listar(client, motivo="inventado") == ["Bruno", "Toto", "Mora"]


def test_los_textos_hablan_de_mascotas(client, moderador, datos):
    contenido = client.get(reverse("panel:alojamientos")).content.decode()

    assert "Mascotas que están o estuvieron en un hogar de tránsito." in contenido
    assert "Mascota u hogar" in contenido


def test_muestra_el_cierre_y_las_extensiones(client, moderador, datos):
    contenido = client.get(reverse("panel:alojamientos"), {"q": "mora"}).content.decode()

    assert "Adopción" in contenido
    assert "Extendido 1 vez" in contenido
    assert f'href="{reverse("panel:hogar", args=[datos["lucia"].pk])}"' in contenido


def test_el_hogar_enlaza_a_sus_alojamientos(client, moderador, datos):
    url = reverse("panel:hogar", args=[datos["lucia"].pk])

    contenido = client.get(url).content.decode()

    assert f"{reverse('panel:alojamientos')}?q=lucia%40example.com" in contenido


def test_un_registrado_no_entra(client):
    client.force_login(crear("ana@example.com", "Ana"), backend=BACKEND_MODELO)

    assert client.get(reverse("panel:alojamientos")).status_code == 404
