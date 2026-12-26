import pytest

from apps.cuentas.models import EstadoCuenta, Rol


def _crear(django_user_model, nombre, **campos):
    return django_user_model.objects.create_user(
        f"{nombre.lower()}@ejemplo.com",
        nombre,
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        **campos,
    )


@pytest.fixture
def ana(django_user_model):
    return _crear(django_user_model, "Ana")


@pytest.fixture
def zoonosis(django_user_model):
    return _crear(django_user_model, "Zoonosis", es_organizacion=True, es_zoonosis=True)


@pytest.fixture
def refugio(django_user_model):
    return _crear(django_user_model, "Refugio", es_organizacion=True)


@pytest.fixture
def moderador(django_user_model):
    return _crear(django_user_model, "Moderador", rol=Rol.MODERADOR)


@pytest.fixture
def administrador(django_user_model):
    return _crear(django_user_model, "Administrador", rol=Rol.ADMINISTRADOR)
