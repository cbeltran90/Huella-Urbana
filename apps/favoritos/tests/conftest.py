import pytest

from apps.cuentas.models import EstadoCuenta
from apps.fichas.models import FichaAnimal


def _crear(django_user_model, nombre):
    return django_user_model.objects.create_user(
        f"{nombre.lower()}@ejemplo.com",
        nombre,
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
    )


@pytest.fixture
def ana(django_user_model):
    return _crear(django_user_model, "Ana")


@pytest.fixture
def beto(django_user_model):
    return _crear(django_user_model, "Beto")


def hacer_ficha(**campos):
    """Una ficha disponible y pública, salvo que se pida otra cosa."""
    datos = {
        "nombre": "Lola",
        "especie": "perro",
        "estado": FichaAnimal.Estado.EN_ADOPCION,
        "es_privada": False,
    }
    return FichaAnimal.objects.create(**{**datos, **campos})
