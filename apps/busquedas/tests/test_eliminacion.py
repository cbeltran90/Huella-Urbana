import pytest

from apps.busquedas.models import BusquedaGuardada
from apps.cuentas.eliminacion import eliminar_cuenta
from apps.cuentas.models import EstadoCuenta, Usuario

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com",
        nombre.title(),
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
    )


def test_al_eliminar_la_cuenta_se_borran_solo_sus_busquedas():
    ana = crear_usuario("ana")
    BusquedaGuardada.objects.create(usuario=ana, especie="perro")
    BusquedaGuardada.objects.create(usuario=ana, especie="gato")
    ajena = BusquedaGuardada.objects.create(usuario=crear_usuario("beto"), especie="perro")

    eliminar_cuenta(ana)

    assert list(BusquedaGuardada.objects.all()) == [ajena]
