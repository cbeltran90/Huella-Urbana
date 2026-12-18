from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command, get_commands
from django.utils import timezone
from model_bakery import baker

from apps.core import tareas
from apps.fichas import ausencia
from apps.fichas.models import FichaAnimal
from apps.notificaciones.models import Notificacion
from apps.publicaciones import ubicacion
from apps.publicaciones.models import Publicacion

from .conftest import DOMICILIO

pytestmark = pytest.mark.django_db

Estado = FichaAnimal.Estado


def ficha_sin_responsable(cuidador, dias, **campos):
    """Una ficha sin responsable a cargo de 'cuidador' desde hace 'dias' días."""
    campos.setdefault("estado", Estado.SIN_RESPONSABLE)
    return baker.make(
        FichaAnimal,
        especie="perro",
        cuidador=cuidador,
        sin_responsable_desde=timezone.localdate() - timedelta(days=dias),
        **campos,
    )


def adopciones(ficha):
    return ficha.publicaciones.filter(tipo=Publicacion.Tipo.ADOPCION)


def test_solo_procesa_las_fichas_con_el_plazo_vencido(ana, con_domicilio):
    vencida = ficha_sin_responsable(ana, 30)
    reciente = ficha_sin_responsable(ana, 29)
    sin_cuidador = ficha_sin_responsable(None, 40)
    en_adopcion = ficha_sin_responsable(ana, 40, estado=Estado.EN_ADOPCION)

    resultado = ausencia.procesar_ausencias()

    assert resultado.declaradas == 1
    for ficha, estado in (
        (vencida, Estado.EN_ADOPCION),
        (reciente, Estado.SIN_RESPONSABLE),
        (sin_cuidador, Estado.SIN_RESPONSABLE),
        (en_adopcion, Estado.EN_ADOPCION),
    ):
        ficha.refresh_from_db()
        assert ficha.estado == estado
    assert adopciones(vencida).count() == 1
    assert not adopciones(reciente).exists()


def test_se_pone_al_dia_si_un_dia_no_corrio(ana, con_domicilio):
    atrasada = ficha_sin_responsable(ana, 45)

    assert ausencia.procesar_ausencias().declaradas == 1

    atrasada.refresh_from_db()
    assert atrasada.estado == Estado.EN_ADOPCION


def test_correrla_dos_veces_no_duplica(ana, con_domicilio):
    ficha = ficha_sin_responsable(ana, 31)

    ausencia.procesar_ausencias()
    segunda = ausencia.procesar_ausencias()

    assert segunda.declaradas == 0
    assert adopciones(ficha).count() == 1
    assert Notificacion.objects.filter(usuario=ana, ficha=ficha).count() == 1


def test_sin_domicilio_no_se_procesa_y_se_reintenta(ana, monkeypatch):
    ficha = ficha_sin_responsable(ana, 31)

    resultado = ausencia.procesar_ausencias()

    ficha.refresh_from_db()
    assert resultado.declaradas == 0
    assert [pk for pk, _ in resultado.omitidas] == [ficha.pk]
    assert ficha.estado == Estado.SIN_RESPONSABLE
    # Al registrar el domicilio, la próxima corrida la procesa.
    monkeypatch.setattr(ubicacion, "punto_de_domicilio", lambda usuario: DOMICILIO)
    assert ausencia.procesar_ausencias().declaradas == 1


def test_una_ficha_con_error_no_frena_a_las_demas(ana, con_domicilio, monkeypatch):
    mala = ficha_sin_responsable(ana, 40)
    buena = ficha_sin_responsable(ana, 35)
    real = ausencia.declarar_ausencia

    def declarar(ficha, *args, **kwargs):
        if ficha.pk == mala.pk:
            raise RuntimeError("falla de prueba")
        return real(ficha, *args, **kwargs)

    monkeypatch.setattr(ausencia, "declarar_ausencia", declarar)

    resultado = ausencia.procesar_ausencias()

    buena.refresh_from_db()
    mala.refresh_from_db()
    assert resultado.fallidas == [mala.pk]
    assert resultado.declaradas == 1
    assert buena.estado == Estado.EN_ADOPCION
    assert mala.estado == Estado.SIN_RESPONSABLE


def test_el_comando_informa_lo_que_hizo(ana, con_domicilio):
    ficha_sin_responsable(ana, 31)
    salida = StringIO()

    call_command("procesar_ausencias", stdout=salida)

    assert "Fichas pasadas a adopción: 1" in salida.getvalue()


def test_el_comando_esta_en_las_tareas_diarias():
    assert "procesar_ausencias" in tareas.DIARIAS
    assert "procesar_ausencias" in get_commands()
