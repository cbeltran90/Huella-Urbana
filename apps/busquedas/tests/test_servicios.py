import pytest

from apps.adopcion.models import Adopcion, Devolucion
from apps.busquedas.models import BusquedaGuardada
from apps.busquedas.servicios import avisar_busquedas
from apps.cuentas.models import EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.notificaciones.models import Notificacion

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com",
        nombre.title(),
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
    )


def crear_ficha(**campos):
    datos = {
        "especie": "perro",
        "tamano": "mediano",
        "color": "Negro con blanco",
        "estado": FichaAnimal.Estado.EN_ADOPCION,
        "es_privada": False,
    }
    return FichaAnimal.objects.create(**{**datos, **campos})


def buscar(usuario, especie="perro", **campos):
    return BusquedaGuardada.objects.create(usuario=usuario, especie=especie, **campos)


@pytest.fixture
def ana():
    return crear_usuario("ana")


def test_avisa_a_quien_busca_un_animal_asi(ana):
    buscar(ana, tamano="mediano", color="negro")
    ficha = crear_ficha()

    assert avisar_busquedas(ficha) == 1

    aviso = Notificacion.objects.get(usuario=ana)
    assert aviso.tipo == Notificacion.Tipo.COINCIDENCIA_BUSQUEDA
    assert aviso.ficha == ficha


def test_sin_tamano_ni_color_sirve_cualquiera(ana):
    buscar(ana)

    assert avisar_busquedas(crear_ficha(tamano="", color="")) == 1


@pytest.mark.parametrize(
    "criterios",
    [{"especie": "gato"}, {"tamano": "grande"}, {"color": "gris"}, {"color": "negro y marrón"}],
)
def test_no_avisa_si_algo_no_coincide(ana, criterios):
    buscar(ana, **criterios)

    assert avisar_busquedas(crear_ficha()) == 0
    assert not Notificacion.objects.exists()


@pytest.mark.parametrize("campo", ["tamano", "color"])
def test_no_avisa_si_la_ficha_no_tiene_el_dato_buscado(ana, campo):
    buscar(ana, tamano="mediano", color="negro")

    assert avisar_busquedas(crear_ficha(**{campo: ""})) == 0


def test_el_color_no_distingue_mayusculas_ni_tildes(ana):
    buscar(ana, color="MARRÓN")

    assert avisar_busquedas(crear_ficha(color="marron claro")) == 1


def test_un_solo_aviso_aunque_coincidan_varias_busquedas(ana):
    buscar(ana)
    buscar(ana, color="negro")

    assert avisar_busquedas(crear_ficha()) == 1
    assert Notificacion.objects.filter(usuario=ana).count() == 1


@pytest.mark.parametrize("rol", ["responsable", "cuidador"])
def test_no_avisa_a_quien_ya_tiene_al_animal(ana, rol):
    beto = crear_usuario("beto")
    buscar(ana)
    buscar(beto)

    assert avisar_busquedas(crear_ficha(**{rol: ana})) == 1
    assert Notificacion.objects.get().usuario == beto


def test_no_avisa_a_quien_la_adopto_y_la_devolvio(ana):
    buscar(ana)
    ficha = crear_ficha()
    adopcion = Adopcion.objects.create(ficha=ficha, adoptante=ana)
    Devolucion.objects.create(adopcion=adopcion, motivo="Me mudo")

    assert avisar_busquedas(ficha) == 0
