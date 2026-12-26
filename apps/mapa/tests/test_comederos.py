from io import StringIO

import pytest
from django.contrib.gis.geos import Point
from django.core.management import call_command
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.mapa import capas
from apps.mapa.forms import ComederoForm
from apps.mapa.models import ComederoBebedero

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
LISTA = "panel:comederos"
NUEVO = "panel:nuevo_comedero"
DATOS = {
    "tipo": "comedero",
    "descripcion": "Al lado de la garita",
    "latitud": "-54.8019",
    "longitud": "-68.3030",
}

pytestmark = pytest.mark.django_db


def crear_usuario(nombre, **campos):
    return Usuario.objects.create_user(
        f"{nombre.lower()}@ejemplo.com",
        nombre,
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        **campos,
    )


@pytest.fixture
def moderador(client):
    usuario = crear_usuario("Moderador", rol=Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture
def comedero():
    return ComederoBebedero.objects.create(
        tipo="comedero",
        descripcion="Al lado de la garita",
        ubicacion=Point(-68.3030, -54.8019, srid=4326),
    )


def url(accion, comedero):
    return reverse(f"panel:{accion}", args=[comedero.pk])


# Los datos


@pytest.mark.parametrize(
    ("cambios", "campo", "mensaje"),
    [
        ({"tipo": ""}, "tipo", "Elegí el tipo"),
        ({"descripcion": " "}, "descripcion", "Describí el lugar"),
        ({"descripcion": "Una mierda"}, "descripcion", "Texto ofensivo"),
        ({"latitud": "", "longitud": ""}, "latitud", "Marcá el punto en el mapa"),
        (
            {"latitud": "-34.6", "longitud": "-58.4"},
            "latitud",
            "El punto tiene que estar en Ushuaia y alrededores",
        ),
    ],
)
def test_rechaza_los_datos_invalidos(cambios, campo, mensaje):
    form = ComederoForm({**DATOS, **cambios})

    assert not form.is_valid()
    assert form.errors[campo] == [mensaje]


# El panel


def test_un_moderador_registra_un_comedero_en_el_punto_exacto(client, moderador):
    assert reverse(NUEVO) in client.get(reverse(LISTA)).content.decode()
    assert "mapa-ubicacion" in client.get(reverse(NUEVO)).content.decode()

    respuesta = client.post(reverse(NUEVO), DATOS, follow=True)

    comedero = ComederoBebedero.objects.get()
    assert (comedero.tipo, comedero.registrado_por) == ("comedero", moderador)
    assert comedero.ubicacion.coords == (-68.3030, -54.8019)
    html = respuesta.content.decode()
    assert "Guardaste el registro." in html
    assert "Al lado de la garita" in html


def test_con_un_dato_invalido_no_guarda(client, moderador):
    html = client.post(reverse(NUEVO), {**DATOS, "latitud": ""}).content.decode()

    assert "Marcá el punto en el mapa" in html
    assert not ComederoBebedero.objects.exists()


def test_edita_un_registro_y_conserva_quien_lo_cargo(client, moderador, comedero):
    otra = crear_usuario("Otra", rol=Rol.MODERADOR)
    ComederoBebedero.objects.update(registrado_por=otra)
    html = client.get(url("editar_comedero", comedero)).content.decode()
    assert 'value="-54.8019"' in html

    client.post(
        url("editar_comedero", comedero), {**DATOS, "tipo": "bebedero", "latitud": "-54.8100"}
    )

    comedero.refresh_from_db()
    assert (comedero.tipo, comedero.ubicacion.y) == ("bebedero", -54.81)
    assert comedero.registrado_por == otra


def test_elimina_un_registro_despues_de_confirmar(client, moderador, comedero):
    assert "¿Eliminar" in client.get(url("eliminar_comedero", comedero)).content.decode()
    assert ComederoBebedero.objects.exists()

    respuesta = client.post(url("eliminar_comedero", comedero), follow=True)

    assert not ComederoBebedero.objects.exists()
    assert "Eliminaste el registro." in respuesta.content.decode()


def test_sin_registros_lo_avisa(client, moderador):
    assert "Todavía no hay comederos" in client.get(reverse(LISTA)).content.decode()


def test_quien_no_modera_no_entra(client, comedero):
    client.force_login(crear_usuario("Ana", es_organizacion=True), backend=BACKEND_MODELO)

    for direccion in (reverse(LISTA), reverse(NUEVO), url("editar_comedero", comedero)):
        assert client.get(direccion).status_code == 404
    assert client.post(url("eliminar_comedero", comedero)).status_code == 404
    assert ComederoBebedero.objects.exists()


# El mapa


def test_esta_en_su_capa_del_mapa_con_la_ubicacion_exacta(client, comedero):
    (punto,) = client.get(reverse("mapa:datos")).json()["features"]

    assert punto["properties"] == {"id": comedero.pk, "tipo": "comedero", "capa": "comederos"}
    assert punto["geometry"]["coordinates"] == [-68.303, -54.8019]


def test_el_mapa_ofrece_la_capa_y_sabe_pedir_su_resumen(client):
    respuesta = client.get(reverse("mapa:mapa"))

    assert "Comederos y bebederos" in respuesta.content.decode()
    config = respuesta.context["capas_config"]
    assert config["resumenes"] == {"comederos": reverse("mapa:comedero", args=[0])}
    assert config["tipos"]["bebedero"] == "Bebedero"
    assert capas.LEYENDAS["comederos"]["letra"] == "C"


def test_el_resumen_lo_ve_cualquiera(client, comedero):
    html = client.get(
        reverse("mapa:comedero", args=[comedero.pk]), headers={"HX-Request": "true"}
    ).content.decode()

    assert "Comedero" in html
    assert "Al lado de la garita" in html
    assert 'id="mapa-resumen"' in html


def test_abierto_directamente_lleva_al_mapa(client, comedero):
    assert client.get(reverse("mapa:comedero", args=[comedero.pk])).url == reverse("mapa:mapa")


# La demo


def test_la_demo_deja_comederos_sin_repetir():
    for _ in range(2):
        call_command("cargar_demo_comederos", stdout=StringIO())

    assert set(ComederoBebedero.objects.values_list("tipo", flat=True)) == {
        "comedero",
        "bebedero",
        "ambos",
    }
    assert ComederoBebedero.objects.count() == 3


def test_la_demo_completa_los_incluye():
    call_command("cargar_demo", stdout=StringIO())

    assert ComederoBebedero.objects.count() == 3
