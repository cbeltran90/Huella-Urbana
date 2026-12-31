import pytest

from apps.fichas.models import FichaAnimal
from apps.publicaciones import vinculacion
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db


def test_la_ficha_de_un_hallazgo_queda_sin_responsable_y_sin_nadie_a_cargo(ana):
    hallazgo = hacer_publicacion(
        ana, tipo=Publicacion.Tipo.HALLAZGO, ficha=None, especie="perro", color="negro"
    )

    ficha = vinculacion.crear_ficha_desde_publicacion(hallazgo, ana)

    assert ficha.estado == FichaAnimal.Estado.SIN_RESPONSABLE
    assert ficha.responsable is None
    assert ficha.cuidador is None
    assert ficha.sin_responsable_desde is None
    hallazgo.refresh_from_db()
    assert hallazgo.ficha == ficha
