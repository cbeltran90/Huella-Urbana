import pytest
from django.db import IntegrityError
from django.db.models import ProtectedError
from model_bakery import baker

from apps.adopcion.models import Adopcion, Devolucion
from apps.adopcion.servicios import tiene_adopcion_registrada
from apps.cuentas.eliminacion import eliminar_cuenta
from apps.fichas import eliminacion as eliminacion_fichas
from apps.fichas import permisos
from apps.fichas.models import FichaAnimal

pytestmark = pytest.mark.django_db


def test_sin_adopcion_la_ficha_no_cuenta_como_adoptada():
    ficha = baker.make(FichaAnimal, especie="perro")
    assert tiene_adopcion_registrada(ficha) is False


def test_con_adopcion_la_ficha_cuenta_como_adoptada(ana, beto):
    ficha = baker.make(FichaAnimal, especie="perro", responsable=ana)
    Adopcion.objects.create(ficha=ficha, adoptante=ana, entregado_por=beto)

    assert tiene_adopcion_registrada(ficha) is True


def test_una_adopcion_devuelta_deja_de_contar(ana):
    ficha = baker.make(FichaAnimal, especie="perro")
    adopcion = Adopcion.objects.create(ficha=ficha, adoptante=ana)
    Devolucion.objects.create(adopcion=adopcion, motivo="Me mudo")

    assert tiene_adopcion_registrada(ficha) is False


def test_si_la_adoptan_de_nuevo_vuelve_a_contar(ana, beto):
    ficha = baker.make(FichaAnimal, especie="perro")
    devuelta = Adopcion.objects.create(ficha=ficha, adoptante=ana)
    Devolucion.objects.create(adopcion=devuelta, motivo="Me mudo")
    Adopcion.objects.create(ficha=ficha, adoptante=beto)

    assert tiene_adopcion_registrada(ficha) is True


def test_una_adopcion_se_devuelve_una_sola_vez(ana):
    adopcion = Adopcion.objects.create(ficha=baker.make(FichaAnimal), adoptante=ana)
    Devolucion.objects.create(adopcion=adopcion, motivo="Me mudo")

    with pytest.raises(IntegrityError):
        Devolucion.objects.create(adopcion=adopcion, motivo="Otra vez")


def test_fichas_y_permisos_de_b_encuentran_la_adopcion(ana):
    """El import tolerante de B tiene que llegar a esta función, no caer en el except.

    La eliminación de cuenta usa tiene_historial, que incluye cualquier adopción (informe 1.2).
    """
    ficha = baker.make(FichaAnimal, especie="perro", responsable=ana)
    Adopcion.objects.create(ficha=ficha, adoptante=ana)

    assert eliminacion_fichas.tiene_historial(ficha) is True
    assert permisos.tiene_adopcion_registrada(ficha) is True


def test_no_se_puede_borrar_una_ficha_con_adopcion(ana):
    ficha = baker.make(FichaAnimal, especie="perro")
    Adopcion.objects.create(ficha=ficha, adoptante=ana)

    with pytest.raises(ProtectedError):
        ficha.delete()


def test_al_eliminar_la_cuenta_se_conserva_la_ficha_adoptada(ana):
    adoptada = baker.make(FichaAnimal, especie="perro", responsable=ana)
    propia = baker.make(FichaAnimal, especie="gato", responsable=ana)
    Adopcion.objects.create(ficha=adoptada, adoptante=ana)

    eliminar_cuenta(ana)

    assert FichaAnimal.objects.filter(pk=adoptada.pk).exists()
    assert not FichaAnimal.objects.filter(pk=propia.pk).exists()
    assert Adopcion.objects.filter(ficha=adoptada, adoptante=ana).exists()
