import pytest
from django.contrib.auth.models import AnonymousUser
from model_bakery import baker

from apps.adopcion.models import Adopcion, Devolucion
from apps.fichas import permisos
from apps.fichas.models import FichaAnimal
from apps.transito.models import Alojamiento, HitoSanitario, PerfilTransito

Estado = FichaAnimal.Estado

pytestmark = pytest.mark.django_db


def test_una_ficha_privada_la_ven_responsable_cuidador_y_moderador(ana, beto, carla, moderador):
    ficha = baker.make(FichaAnimal, responsable=ana, cuidador=beto, es_privada=True)

    assert permisos.puede_ver(ana, ficha)
    assert permisos.puede_ver(beto, ficha)
    assert permisos.puede_ver(moderador, ficha)
    assert not permisos.puede_ver(carla, ficha)
    assert not permisos.puede_ver(AnonymousUser(), ficha)


def test_una_ficha_que_no_es_privada_la_ve_cualquier_usuario(ana, carla):
    ficha = baker.make(FichaAnimal, responsable=ana, es_privada=False)

    assert permisos.puede_ver(carla, ficha)


def test_editan_responsable_cuidador_y_moderador(ana, beto, carla, moderador):
    ficha = baker.make(FichaAnimal, responsable=ana, cuidador=beto)

    assert permisos.puede_editar(ana, ficha)
    assert permisos.puede_editar(beto, ficha)
    assert permisos.puede_editar(moderador, ficha)
    assert not permisos.puede_editar(carla, ficha)
    assert not permisos.puede_editar(AnonymousUser(), ficha)


def test_solo_el_responsable_da_de_baja_una_ficha_registrada(ana, beto, moderador):
    ficha = baker.make(FichaAnimal, responsable=ana, cuidador=beto, estado=Estado.REGISTRADO)

    assert permisos.puede_dar_de_baja(ana, ficha)
    assert not permisos.puede_dar_de_baja(beto, ficha)
    assert not permisos.puede_dar_de_baja(moderador, ficha)


@pytest.mark.parametrize("estado", [Estado.SIN_RESPONSABLE, Estado.EN_ADOPCION, Estado.EN_TRANSITO])
def test_no_hay_baja_en_los_demas_estados(ana, estado):
    ficha = baker.make(FichaAnimal, responsable=ana, estado=estado)

    assert not permisos.puede_dar_de_baja(ana, ficha)


def test_una_ficha_que_estuvo_en_transito_no_se_da_de_baja(ana, beto):
    ficha = baker.make(FichaAnimal, responsable=ana, estado=Estado.REGISTRADO)
    baker.make(Alojamiento, ficha=ficha, hogar=baker.make(PerfilTransito, usuario=beto))

    assert permisos.tiene_historial(ficha)
    assert not permisos.puede_dar_de_baja(ana, ficha)


def test_una_ficha_con_una_adopcion_devuelta_no_se_da_de_baja(ana, beto):
    ficha = baker.make(FichaAnimal, responsable=ana, estado=Estado.REGISTRADO)
    baker.make(Devolucion, adopcion=baker.make(Adopcion, ficha=ficha, adoptante=beto))

    assert not permisos.tiene_adopcion_registrada(ficha)
    assert permisos.tiene_historial(ficha)
    assert not permisos.puede_dar_de_baja(ana, ficha)


def _con_fusionada(responsable):
    """Una ficha registrada sin historial propio, con otra fusionada en ella."""
    principal = baker.make(FichaAnimal, responsable=responsable, estado=Estado.REGISTRADO)
    fusionada = baker.make(FichaAnimal, estado=Estado.REGISTRADO, fusionada_en=principal)
    return principal, fusionada


def test_con_una_fusionada_con_adopcion_devuelta_no_se_da_de_baja(ana, beto):
    principal, fusionada = _con_fusionada(ana)
    baker.make(Devolucion, adopcion=baker.make(Adopcion, ficha=fusionada, adoptante=beto))

    assert permisos.tiene_historial(principal)
    assert not permisos.puede_dar_de_baja(ana, principal)


def test_con_una_fusionada_con_estadia_no_se_da_de_baja(ana, beto):
    principal, fusionada = _con_fusionada(ana)
    baker.make(Alojamiento, ficha=fusionada, hogar=baker.make(PerfilTransito, usuario=beto))

    assert permisos.tiene_historial(principal)
    assert not permisos.puede_dar_de_baja(ana, principal)


def test_con_una_fusionada_con_hito_no_se_da_de_baja(ana, beto, carla):
    principal, fusionada = _con_fusionada(ana)
    hogar = baker.make(PerfilTransito, usuario=beto)
    # La estadía es de otra ficha, así lo único que tiene la fusionada es el hito.
    otra = baker.make(FichaAnimal, estado=Estado.REGISTRADO, responsable=carla)
    estadia = baker.make(Alojamiento, ficha=otra, hogar=hogar)
    baker.make(HitoSanitario, ficha=fusionada, hogar=hogar, alojamiento=estadia)

    assert permisos.tiene_historial(principal)
    assert not permisos.puede_dar_de_baja(ana, principal)


def test_con_una_fusionada_sin_historial_se_puede_dar_de_baja(ana):
    principal, _ = _con_fusionada(ana)

    assert not permisos.tiene_historial(principal)
    assert permisos.puede_dar_de_baja(ana, principal)


def test_el_historial_de_la_principal_no_cuenta_para_la_fusionada(ana, beto):
    principal, fusionada = _con_fusionada(ana)
    baker.make(Alojamiento, ficha=principal, hogar=baker.make(PerfilTransito, usuario=beto))

    assert not permisos.tiene_historial(fusionada)


def test_una_ficha_sin_historial_no_lo_tiene(ana):
    ficha = baker.make(FichaAnimal, responsable=ana, estado=Estado.REGISTRADO)

    assert not permisos.tiene_historial(ficha)


def test_sin_adopcion_registrada_la_ficha_no_figura_como_adoptada(ana):
    ficha = baker.make(FichaAnimal, responsable=ana)

    assert permisos.tiene_adopcion_registrada(ficha) is False
