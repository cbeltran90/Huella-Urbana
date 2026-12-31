import pytest
from django.contrib.auth.models import AnonymousUser
from model_bakery import baker

from apps.cuentas.models import Rol, Usuario
from apps.cuentas.moderacion import puede_moderar
from apps.fichas.permisos import es_moderador

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("rol", "esperado"),
    [(Rol.MODERADOR, True), (Rol.ADMINISTRADOR, True), (Rol.REGISTRADO, False)],
)
def test_solo_moderadores_y_administradores(rol, esperado):
    usuario = baker.make(Usuario, rol=rol)

    assert puede_moderar(usuario) is esperado
    assert es_moderador(usuario) is esperado


def test_sin_usuario_o_sin_sesion_no_modera():
    assert puede_moderar(None) is False
    assert puede_moderar(AnonymousUser()) is False
