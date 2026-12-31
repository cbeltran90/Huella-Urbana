import pytest
from model_bakery import baker

from apps.fichas.models import FichaAnimal
from apps.imagenes import servicios
from apps.imagenes.models import Fotografia

from .conftest import crear_imagen

pytestmark = pytest.mark.django_db

DUPLICADA = Fotografia.MotivoRevision.DUPLICADA


def subir(autor, ficha):
    return servicios.registrar_fotografia(archivo=crear_imagen(), autor=autor, ficha=ficha)


def test_la_foto_propia_de_un_hallazgo_no_se_marca(ana, vision_falsa):
    # Un hallazgo no tiene responsable: antes la foto de Ana parecía de otra persona.
    primera = baker.make(FichaAnimal, responsable=None)
    segunda = baker.make(FichaAnimal, responsable=None)
    subir(ana, primera)

    foto = subir(ana, segunda)

    assert foto.motivo_revision == ""


def test_la_de_otra_persona_sigue_marcandose(ana, beto, vision_falsa):
    subir(ana, baker.make(FichaAnimal, responsable=None))

    foto = subir(beto, baker.make(FichaAnimal, responsable=None))

    assert foto.motivo_revision == DUPLICADA


def test_cuenta_quien_subio_la_foto_y_no_el_responsable_de_la_ficha(ana, beto, vision_falsa):
    # Beto subió la foto a una ficha de Ana: para Ana es una foto ajena.
    ficha_de_ana = baker.make(FichaAnimal, responsable=ana)
    subir(beto, ficha_de_ana)

    foto = subir(ana, baker.make(FichaAnimal, responsable=ana))

    assert foto.motivo_revision == DUPLICADA


def test_si_no_se_sabe_quien_la_subio_se_mira_al_responsable(ana, vision_falsa):
    ficha_de_ana = baker.make(FichaAnimal, responsable=ana)
    vieja = subir(ana, ficha_de_ana)
    Fotografia.objects.filter(pk=vieja.pk).update(subida_por=None)

    foto = subir(ana, baker.make(FichaAnimal, responsable=ana))

    assert foto.motivo_revision == ""


def test_sin_autor_se_compara_con_todas(ana, vision_falsa):
    subir(ana, baker.make(FichaAnimal, responsable=ana))

    foto = servicios.registrar_fotografia(
        archivo=crear_imagen(), autor=None, ficha=baker.make(FichaAnimal)
    )

    assert foto.motivo_revision == DUPLICADA
