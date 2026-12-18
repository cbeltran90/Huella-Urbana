import sys
import types
from datetime import timedelta
from unittest import mock

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.cuentas.models import Domicilio, EstadoCuenta, Sancion, Usuario
from apps.fichas.models import FichaAnimal
from apps.publicaciones.models import Publicacion
from apps.transito import hitos, relevo
from apps.transito.models import Alojamiento, PerfilTransito

CLAVE = "clave-de-prueba-1"
PUNTO = Point(-68.3040, -54.8025, srid=4326)

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )


def crear_hogar(nombre, *, con_domicilio=True):
    usuario = crear_usuario(nombre)
    PerfilTransito.objects.create(
        usuario=usuario,
        especies_aceptadas="perro",
        tamano_maximo="grande",
        duracion_maxima_dias=30,
        cupo_declarado=2,
    )
    if con_domicilio:
        Domicilio.objects.create(usuario=usuario, ubicacion=PUNTO, ubicacion_desplazada=PUNTO)
    return usuario


def en_transito(hogar):
    """Mascota en tránsito en el hogar, como queda después de registrar el ingreso."""
    ficha = FichaAnimal.objects.create(
        nombre="Toto",
        especie="perro",
        tamano="mediano",
        estado=FichaAnimal.Estado.EN_TRANSITO,
        es_privada=False,
        cuidador=hogar,
    )
    Alojamiento.objects.create(
        ficha=ficha,
        hogar=hogar.perfil_transito,
        fecha_fin_prevista=timezone.localdate() + timedelta(days=30),
    )
    return ficha


def suspender(usuario):
    Sancion.objects.create(
        usuario=usuario,
        email_hash="hash",
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Prueba",
        fin=timezone.now() + timedelta(days=7),
    )


@pytest.fixture
def lucia():
    return crear_hogar("lucia")


# --- Quién puede ---


def test_el_hogar_a_cargo_puede_buscar_relevo(lucia):
    assert relevo.puede_buscar_relevo(lucia, en_transito(lucia)) is True


def test_otro_usuario_no_puede(lucia):
    ficha = en_transito(lucia)

    assert relevo.puede_buscar_relevo(crear_usuario("carla"), ficha) is False
    assert relevo.puede_buscar_relevo(AnonymousUser(), ficha) is False


def test_un_hogar_suspendido_no_puede(lucia):
    ficha = en_transito(lucia)
    suspender(lucia)

    assert relevo.puede_buscar_relevo(lucia, ficha) is False


# --- Buscar relevo ---


def test_pasa_a_adopcion_publica_y_el_animal_sigue_en_el_hogar(lucia):
    ficha = en_transito(lucia)

    publicacion = relevo.buscar_relevo(ficha, lucia)

    assert ficha.estado == FichaAnimal.Estado.EN_ADOPCION
    assert publicacion.tipo == Publicacion.Tipo.ADOPCION
    assert publicacion.estado == Publicacion.Estado.VIGENTE
    assert publicacion.autor == lucia
    assert publicacion.etiqueta_urgente is False
    assert relevo.alojamiento_abierto(ficha) is not None


def test_puede_marcarla_urgente(lucia):
    publicacion = relevo.buscar_relevo(en_transito(lucia), lucia, urgente=True)

    publicacion.refresh_from_db()
    assert publicacion.etiqueta_urgente is True


def test_mientras_busca_relevo_el_hogar_puede_seguir_registrando_hitos(lucia):
    ficha = en_transito(lucia)

    relevo.buscar_relevo(ficha, lucia)

    assert hitos.puede_registrar_hito(lucia, ficha) is True


def test_avisa_a_las_busquedas_despues_de_guardar(lucia, django_capture_on_commit_callbacks):
    ficha = en_transito(lucia)

    with mock.patch.object(relevo, "avisar_busquedas") as avisar:
        with django_capture_on_commit_callbacks(execute=True):
            relevo.buscar_relevo(ficha, lucia)

    avisar.assert_called_once()
    assert avisar.call_args.args[0].pk == ficha.pk


def test_otro_usuario_no_cambia_nada(lucia):
    ficha = en_transito(lucia)

    with pytest.raises(relevo.RelevoNoPermitido, match="Solo el hogar"):
        relevo.buscar_relevo(ficha, crear_usuario("carla"))
    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_TRANSITO
    assert not Publicacion.objects.filter(ficha=ficha).exists()


def test_suspendido_no_cambia_nada(lucia):
    ficha = en_transito(lucia)
    suspender(lucia)

    with pytest.raises(relevo.RelevoNoPermitido):
        relevo.buscar_relevo(ficha, lucia)
    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_TRANSITO


def test_no_se_repite_si_ya_esta_en_adopcion(lucia):
    ficha = en_transito(lucia)
    relevo.buscar_relevo(ficha, lucia)

    with pytest.raises(relevo.RelevoNoPermitido):
        relevo.buscar_relevo(ficha, lucia)
    assert Publicacion.objects.filter(ficha=ficha).count() == 1


def test_sin_alojamiento_abierto_no_se_puede(lucia):
    ficha = en_transito(lucia)
    Alojamiento.objects.filter(ficha=ficha).update(fecha_fin_real=timezone.localdate())

    with pytest.raises(relevo.RelevoNoPermitido):
        relevo.buscar_relevo(ficha, lucia)


def test_sin_domicilio_no_publica():
    hogar = crear_hogar("romina", con_domicilio=False)
    ficha = en_transito(hogar)

    with pytest.raises(relevo.RelevoNoPermitido, match="domicilio"):
        relevo.buscar_relevo(ficha, hogar)
    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_TRANSITO


def test_el_sistema_lo_hace_a_nombre_del_hogar_y_sin_urgente(lucia):
    ficha = en_transito(lucia)

    publicacion = relevo.buscar_relevo(ficha, None, urgente=True)

    assert ficha.estado == FichaAnimal.Estado.EN_ADOPCION
    assert publicacion.autor == lucia
    publicacion.refresh_from_db()
    assert publicacion.etiqueta_urgente is False


# --- Aviso a las búsquedas (tolerante) ---


def test_si_todavia_no_existen_las_busquedas_no_falla(monkeypatch, lucia):
    monkeypatch.setattr(relevo, "MODULO_BUSQUEDAS", "apps.no_existe.servicios")

    assert relevo.avisar_busquedas(en_transito(lucia)) is False


def test_si_existen_las_busquedas_las_llama(monkeypatch, lucia):
    llamadas = []
    modulo = types.ModuleType("busquedas_de_prueba")
    modulo.avisar_busquedas = llamadas.append
    monkeypatch.setitem(sys.modules, "busquedas_de_prueba", modulo)
    monkeypatch.setattr(relevo, "MODULO_BUSQUEDAS", "busquedas_de_prueba")
    ficha = en_transito(lucia)

    assert relevo.avisar_busquedas(ficha) is True
    assert llamadas == [ficha]


def test_si_las_busquedas_fallan_no_rompe(monkeypatch, lucia):
    def romper(ficha):
        raise RuntimeError("se rompió")

    modulo = types.ModuleType("busquedas_que_fallan")
    modulo.avisar_busquedas = romper
    monkeypatch.setitem(sys.modules, "busquedas_que_fallan", modulo)
    monkeypatch.setattr(relevo, "MODULO_BUSQUEDAS", "busquedas_que_fallan")

    assert relevo.avisar_busquedas(en_transito(lucia)) is False
