import pytest
from django.contrib.auth.models import AnonymousUser

from apps.contenidos import caniles
from apps.contenidos.forms import EstadoCanilForm
from apps.contenidos.models import EstadoCanil

pytestmark = pytest.mark.django_db


# Quién lo actualiza


@pytest.mark.parametrize("rol", ["zoonosis", "administrador"])
def test_lo_actualizan_zoonosis_y_los_administradores(request, rol):
    assert caniles.puede_actualizar(request.getfixturevalue(rol))


@pytest.mark.parametrize("rol", ["ana", "refugio", "moderador"])
def test_los_demas_no_lo_actualizan(request, rol):
    usuario = request.getfixturevalue(rol)

    assert not caniles.puede_actualizar(usuario)
    with pytest.raises(caniles.ActualizacionNoPermitida):
        caniles.actualizar(usuario, animales_en_adopcion=1, capacidad_recibir=1)
    assert not EstadoCanil.objects.exists()


def test_un_visitante_no_lo_actualiza():
    assert not caniles.puede_actualizar(AnonymousUser())


# El estado


def test_sin_actualizaciones_no_hay_estado():
    assert caniles.estado_actual() is None


def test_el_estado_actual_es_el_ultimo_y_los_anteriores_quedan(zoonosis, administrador):
    caniles.actualizar(zoonosis, animales_en_adopcion=12, capacidad_recibir=3)
    caniles.actualizar(administrador, animales_en_adopcion=10, capacidad_recibir=0)

    actual = caniles.estado_actual()

    assert (actual.animales_en_adopcion, actual.capacidad_recibir) == (10, 0)
    assert actual.actualizado_por == administrador
    assert EstadoCanil.objects.count() == 2


# Los valores (2A)


def test_cero_es_un_valor_valido():
    form = EstadoCanilForm({"animales_en_adopcion": "0", "capacidad_recibir": "0"})

    assert form.is_valid()


@pytest.mark.parametrize("campo", ["animales_en_adopcion", "capacidad_recibir"])
@pytest.mark.parametrize("valor", ["", "-1", "2.5", "muchos", "1000"])
def test_rechaza_los_valores_invalidos(campo, valor):
    form = EstadoCanilForm({"animales_en_adopcion": "1", "capacidad_recibir": "1", campo: valor})

    assert not form.is_valid()
    assert form.errors[campo] == ["Ingresá un número entero entre 0 y 999"]


def test_el_formulario_habla_de_mascotas():
    form = EstadoCanilForm()

    assert form.fields["animales_en_adopcion"].label == "Mascotas en adopción"
    assert form.fields["capacidad_recibir"].label == "Mascotas que pueden recibir"
