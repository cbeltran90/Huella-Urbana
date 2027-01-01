import pytest
from model_bakery import baker

from apps.adopcion.models import Adopcion, Devolucion
from apps.cuentas import eliminacion as eliminacion_cuenta
from apps.fichas import eliminacion
from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.transito.models import Alojamiento, PerfilTransito

pytestmark = pytest.mark.django_db


def _ficha(responsable, **campos):
    return baker.make(
        FichaAnimal, responsable=responsable, estado=FichaAnimal.Estado.REGISTRADO, **campos
    )


def test_se_borran_las_fichas_registradas_de_la_persona_y_no_las_ajenas(ana, beto):
    _ficha(ana)
    _ficha(ana)
    ajena = _ficha(beto)

    eliminacion_cuenta.eliminar_cuenta(ana)

    assert list(FichaAnimal.objects.all()) == [ajena]


def test_se_borran_las_fotografias_de_las_fichas_borradas(ana):
    ficha = _ficha(ana)
    baker.make(Fotografia, ficha=ficha, archivo="no-existe.jpg")

    eliminacion_cuenta.eliminar_cuenta(ana)

    assert not Fotografia.objects.exists()


def test_se_conservan_las_fichas_con_historial(ana, monkeypatch):
    adoptada = _ficha(ana)
    _ficha(ana)
    monkeypatch.setattr(eliminacion, "tiene_historial", lambda f: f.pk == adoptada.pk)

    eliminacion_cuenta.eliminar_cuenta(ana)

    adoptada.refresh_from_db()
    ana.refresh_from_db()
    assert FichaAnimal.objects.count() == 1
    assert adoptada.responsable == ana
    assert ana.estado_cuenta == "eliminada"  # la ficha puede mostrar "usuario eliminado"


def test_una_ficha_con_una_fusionada_con_adopcion_devuelta_se_conserva_sin_error(ana, beto):
    principal = _ficha(ana)
    fusionada = baker.make(
        FichaAnimal, estado=FichaAnimal.Estado.REGISTRADO, fusionada_en=principal
    )
    baker.make(Devolucion, adopcion=baker.make(Adopcion, ficha=fusionada, adoptante=beto))

    eliminacion_cuenta.eliminar_cuenta(ana)

    assert FichaAnimal.objects.filter(pk=principal.pk).exists()
    assert FichaAnimal.objects.filter(pk=fusionada.pk).exists()


def test_una_ficha_que_estuvo_en_transito_se_conserva_sin_error(ana, beto):
    ficha = _ficha(ana)
    baker.make(Alojamiento, ficha=ficha, hogar=baker.make(PerfilTransito, usuario=beto))

    eliminacion_cuenta.eliminar_cuenta(ana)

    ficha.refresh_from_db()
    ana.refresh_from_db()
    assert ficha.responsable == ana
    assert ana.estado_cuenta == "eliminada"


def test_se_le_quita_el_contacto_como_cuidadora_de_fichas_ajenas(ana, beto):
    ficha = _ficha(beto, cuidador=ana, cuidador_contacto="2901-555555")

    eliminacion_cuenta.eliminar_cuenta(ana)

    ficha.refresh_from_db()
    assert ficha.cuidador is None and ficha.cuidador_contacto == ""
    assert ficha.responsable == beto
