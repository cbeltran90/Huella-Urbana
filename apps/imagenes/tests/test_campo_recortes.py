import pytest

from apps.fichas.forms import FichaConFotosForm
from apps.imagenes.forms import CampoRecortes
from apps.imagenes.recorte import Recorte, de_la_foto
from apps.publicaciones.forms import (
    AltaAdopcionForm,
    ExtravioForm,
    HallazgoForm,
    PeligrosoForm,
    SilvestreForm,
)


def test_lee_un_recorte_por_foto_y_lo_que_no_entiende_queda_en_none():
    recortes = CampoRecortes().clean("0,0,0.5;;basura;0.25,0.1,0.5")

    assert recortes == [Recorte(0, 0, 0.5), None, None, Recorte(0.25, 0.1, 0.5)]


@pytest.mark.parametrize("valor", ["", None, "basura", ";" * 500, "1," * 1000])
def test_nunca_da_error(valor):
    recortes = CampoRecortes().clean(valor)

    assert all(recorte is None for recorte in recortes)


def test_de_la_foto_devuelve_none_si_no_vino_su_recorte():
    recortes = [Recorte(0, 0, 0.5)]

    assert de_la_foto(recortes, 0) == Recorte(0, 0, 0.5)
    assert de_la_foto(recortes, 1) is None


@pytest.mark.parametrize(
    "formulario",
    [ExtravioForm, HallazgoForm, PeligrosoForm, AltaAdopcionForm, FichaConFotosForm],
)
def test_los_formularios_con_fotos_tienen_el_campo_oculto(formulario):
    campo = formulario.base_fields["recortes"]

    assert isinstance(campo, CampoRecortes)
    assert campo.widget.is_hidden


def test_fauna_silvestre_no_tiene_recorte():
    assert "recortes" not in SilvestreForm().fields


def test_el_campo_oculto_no_aparece_entre_los_datos_de_la_ficha():
    nombres = [campo.name for campo in FichaConFotosForm().campos_datos()]

    assert "recortes" not in nombres
