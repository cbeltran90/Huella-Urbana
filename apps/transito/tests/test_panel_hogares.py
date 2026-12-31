from datetime import timedelta

import pytest
from django.contrib.admin.models import LogEntry
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito import servicios
from apps.transito.models import Alojamiento, PerfilTransito

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO, estado=EstadoCuenta.ACTIVA):
    return Usuario.objects.create_user(email, nombre, CLAVE, estado_cuenta=estado, rol=rol)


def hacer_hogar(usuario, activo=True, **campos):
    datos = {
        "especies_aceptadas": "perro,gato",
        "tamano_maximo": "mediano",
        "duracion_maxima_dias": 30,
        "cupo_declarado": 2,
        **campos,
    }
    return PerfilTransito.objects.create(usuario=usuario, activo=activo, **datos)


def alojar(perfil, nombre="Bruno"):
    ficha = FichaAnimal.objects.create(nombre=nombre, especie="perro")
    return Alojamiento.objects.create(
        ficha=ficha, hogar=perfil, fecha_fin_prevista=timezone.localdate() + timedelta(days=20)
    )


@pytest.fixture
def moderador(client):
    usuario = crear("mod@example.com", "Moderadora", Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def hogares():
    lucia = hacer_hogar(crear("lucia@example.com", "Lucia"))
    tomas = hacer_hogar(crear("tomas@example.com", "Tomas"), activo=False)
    borrada = crear("borrada@example.com", "Borrada", estado=EstadoCuenta.ELIMINADA)
    hacer_hogar(borrada, activo=False)
    alojar(lucia)
    return {"lucia": lucia, "tomas": tomas}


def listar(client, **filtros):
    respuesta = client.get(reverse("panel:hogares"), filtros)
    return [perfil.usuario.nombre_usuario for perfil in respuesta.context["hogares"]]


def test_lista_los_hogares_sin_los_de_cuentas_eliminadas(client, moderador, hogares):
    assert listar(client) == ["Lucia", "Tomas"]


def test_filtra_por_rol(client, moderador, hogares):
    assert listar(client, estado="con_rol") == ["Lucia"]
    assert listar(client, estado="sin_rol") == ["Tomas"]


def test_busca_por_correo_o_nombre(client, moderador, hogares):
    assert listar(client, q="tomas@") == ["Tomas"]
    assert listar(client, q="luc") == ["Lucia"]


def test_un_filtro_que_no_existe_muestra_todos(client, moderador, hogares):
    assert listar(client, estado="inventado") == ["Lucia", "Tomas"]


def test_muestra_cuantos_aloja(client, moderador, hogares):
    contenido = client.get(reverse("panel:hogares")).content.decode()

    assert "Aloja 1 de 2" in contenido
    assert "Sin el rol" in contenido


def test_el_detalle_muestra_el_perfil_y_los_animales(client, moderador, hogares):
    respuesta = client.get(reverse("panel:hogar", args=[hogares["lucia"].pk]))

    contenido = respuesta.content.decode()
    assert "Perro, Gato" in contenido
    assert "Bruno" in contenido
    assert "Mascotas que aloja hoy" in contenido
    assert "No se puede retirar el rol mientras tenga mascotas a su cargo." in contenido
    assert reverse("panel:retirar_rol", args=[hogares["lucia"].pk]) not in contenido


def test_no_muestra_el_detalle_de_una_cuenta_eliminada(client, moderador, hogares):
    borrada = Usuario.objects.get(email="borrada@example.com")

    assert client.get(reverse("panel:hogar", args=[borrada.pk])).status_code == 404


def test_pide_confirmacion_antes_de_retirar(client, moderador):
    perfil = hacer_hogar(crear("ana@example.com", "Ana"))

    respuesta = client.get(reverse("panel:retirar_rol", args=[perfil.pk]))

    assert respuesta.status_code == 200
    assert "¿Seguro que querés retirar el rol" in respuesta.content.decode()
    perfil.refresh_from_db()
    assert perfil.activo is True


def test_retira_el_rol_y_lo_registra(client, moderador):
    ana = crear("ana@example.com", "Ana")
    perfil = hacer_hogar(ana)

    respuesta = client.post(reverse("panel:retirar_rol", args=[perfil.pk]))

    assert respuesta["Location"].endswith("?hecho=retirado")
    assert servicios.es_hogar_de_transito(ana) is False
    assert LogEntry.objects.filter(
        object_id=str(ana.pk), change_message=servicios.REGISTRO_RETIRO
    ).exists()


def test_no_retira_el_rol_si_tiene_animales_a_cargo(client, moderador, hogares):
    respuesta = client.post(reverse("panel:retirar_rol", args=[hogares["lucia"].pk]))

    assert respuesta.status_code == 200
    assert servicios.MENSAJE_RETIRO_CON_ANIMALES in respuesta.content.decode()
    hogares["lucia"].refresh_from_db()
    assert hogares["lucia"].activo is True


def test_un_perfil_ya_desactivado_vuelve_a_sus_datos(client, moderador, hogares):
    url = reverse("panel:retirar_rol", args=[hogares["tomas"].pk])

    respuesta = client.post(url)

    assert respuesta["Location"] == reverse("panel:hogar", args=[hogares["tomas"].pk])


def test_la_cuenta_enlaza_a_su_hogar(client, moderador, hogares):
    url = reverse("panel:usuario", args=[hogares["lucia"].pk])

    contenido = client.get(url).content.decode()

    assert f'href="{reverse("panel:hogar", args=[hogares["lucia"].pk])}"' in contenido


@pytest.mark.parametrize("nombre_url", ["panel:hogares", "panel:hogar", "panel:retirar_rol"])
def test_un_registrado_no_entra(client, hogares, nombre_url):
    client.force_login(crear("ana@example.com", "Ana"), backend=BACKEND_MODELO)
    args = [] if nombre_url == "panel:hogares" else [hogares["lucia"].pk]

    assert client.get(reverse(nombre_url, args=args)).status_code == 404
