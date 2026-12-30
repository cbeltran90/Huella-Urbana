from datetime import date, datetime
from io import StringIO
from unittest import mock

import pytest
from django.core.management import CommandError, call_command

from apps.core import tareas
from apps.core.management.commands import tareas_programadas

HOY = date(2026, 12, 18)


def a_las(hora, minuto, dia=HOY):
    return datetime(dia.year, dia.month, dia.day, hora, minuto)


@pytest.fixture
def listas(monkeypatch):
    """Listas de tareas propias del test, para no depender de las reales."""
    monkeypatch.setattr(tareas, "CADA_MINUTO", ["minuto_a", "minuto_b"])
    monkeypatch.setattr(tareas, "DIARIAS", ["diaria"])


# --- Qué toca correr ---


@pytest.mark.usefixtures("listas")
def test_fuera_de_la_franja_solo_corren_las_de_cada_minuto():
    nombres, ultima = tareas.tareas_a_correr(a_las(10, 0), None)

    assert nombres == ["minuto_a", "minuto_b"]
    assert ultima is None


@pytest.mark.usefixtures("listas")
def test_a_las_tres_corren_tambien_las_diarias():
    nombres, ultima = tareas.tareas_a_correr(a_las(3, 0), None)

    assert nombres == ["minuto_a", "minuto_b", "diaria"]
    assert ultima == HOY


@pytest.mark.usefixtures("listas")
def test_las_diarias_corren_una_sola_vez_por_dia():
    _, ultima = tareas.tareas_a_correr(a_las(3, 0), None)

    nombres, _ = tareas.tareas_a_correr(a_las(3, 1), ultima)

    assert "diaria" not in nombres


@pytest.mark.usefixtures("listas")
def test_si_se_salteo_las_tres_en_punto_corren_dentro_de_la_franja():
    nombres, _ = tareas.tareas_a_correr(a_las(3, 29), None)

    assert "diaria" in nombres


@pytest.mark.usefixtures("listas")
def test_despues_de_la_franja_ya_no_corren():
    nombres, _ = tareas.tareas_a_correr(a_las(3, 30), None)

    assert "diaria" not in nombres


@pytest.mark.usefixtures("listas")
def test_al_dia_siguiente_vuelven_a_correr():
    _, ultima = tareas.tareas_a_correr(a_las(3, 0), None)

    nombres, nueva = tareas.tareas_a_correr(a_las(3, 0, date(2026, 12, 19)), ultima)

    assert "diaria" in nombres
    assert nueva == date(2026, 12, 19)


def test_el_envio_de_push_corre_cada_minuto():
    assert "enviar_notificaciones" in tareas.CADA_MINUTO


def test_la_retencion_de_notificaciones_corre_a_diario():
    assert "borrar_notificaciones_viejas" in tareas.DIARIAS


# --- El comando ---


def ejecutar(*argumentos):
    salida, errores = StringIO(), StringIO()
    call_command("tareas_programadas", *argumentos, stdout=salida, stderr=errores)
    return salida.getvalue(), errores.getvalue()


@pytest.mark.usefixtures("listas")
def test_una_vez_corre_las_de_cada_minuto():
    with mock.patch.object(tareas_programadas, "call_command") as llamar:
        ejecutar("--una-vez")

    assert [c.args[0] for c in llamar.call_args_list] == ["minuto_a", "minuto_b"]


@pytest.mark.usefixtures("listas")
def test_con_diarias_corre_tambien_las_diarias():
    with mock.patch.object(tareas_programadas, "call_command") as llamar:
        ejecutar("--una-vez", "--diarias")

    assert [c.args[0] for c in llamar.call_args_list] == ["minuto_a", "minuto_b", "diaria"]


@pytest.mark.usefixtures("listas")
def test_si_una_tarea_falla_las_demas_siguen():
    def llamar(nombre, **opciones):
        if nombre == "minuto_a":
            raise RuntimeError("se rompió")

    with mock.patch.object(tareas_programadas, "call_command", side_effect=llamar) as simulado:
        _, errores = ejecutar("--una-vez")

    assert [c.args[0] for c in simulado.call_args_list] == ["minuto_a", "minuto_b"]
    assert "Falló la tarea programada minuto_a." in errores


def test_diarias_sin_una_vez_da_error():
    with pytest.raises(CommandError, match="junto con --una-vez"):
        ejecutar("--diarias")
