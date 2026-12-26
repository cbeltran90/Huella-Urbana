from datetime import datetime, timedelta

import pytest
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.cuentas.models import EstadoCuenta, Rol
from apps.fichas.models import FichaAnimal
from apps.publicaciones.models import Publicacion

CENTRO = (-68.3030, -54.8019)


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
def moderador(django_user_model):
    return _crear(django_user_model, "Moderador", rol=Rol.MODERADOR)


@pytest.fixture
def organizacion(django_user_model):
    return _crear(django_user_model, "Refugio", es_organizacion=True)


def el_dia(fecha, hora=12):
    """La fecha a esa hora local, con zona horaria."""
    return timezone.make_aware(datetime(fecha.year, fecha.month, fecha.day, hora))


def publicar(tipo="extravio", *, hace=0, punto=CENTRO, hora=12, **campos):
    """Una publicación de hace tantos días."""
    datos = {"especie": "" if tipo == "silvestre" else "perro", **campos}
    fecha = el_dia(timezone.localdate() - timedelta(days=hace), hora)
    return Publicacion.objects.create(
        tipo=tipo, ubicacion=Point(*punto, srid=4326), fecha=fecha, **datos
    )


def hacer_ficha(**campos):
    return FichaAnimal.objects.create(**{"especie": "perro", "es_privada": False, **campos})
