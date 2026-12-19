from datetime import timedelta
from io import StringIO
from unittest import mock

import pytest
from django.contrib.gis.geos import Point
from django.core.management import call_command
from django.utils import timezone

from apps.core import tareas
from apps.cuentas.models import Domicilio, EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito import vencimiento
from apps.transito.models import Alojamiento, PerfilTransito

CLAVE = "clave-de-prueba-1"
PUNTO = Point(-68.3040, -54.8025, srid=4326)

pytestmark = pytest.mark.django_db


def ejecutar(*argumentos):
    salida = StringIO()
    call_command("procesar_vencimientos_transito", *argumentos, stdout=salida)
    return salida.getvalue()


def test_procesa_los_vencimientos_y_muestra_el_resumen():
    lucia = Usuario.objects.create_user(
        "lucia@example.com", "Lucia", CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )
    PerfilTransito.objects.create(
        usuario=lucia,
        especies_aceptadas="perro",
        tamano_maximo="grande",
        duracion_maxima_dias=60,
        cupo_declarado=3,
    )
    Domicilio.objects.create(usuario=lucia, ubicacion=PUNTO, ubicacion_desplazada=PUNTO)
    ficha = FichaAnimal.objects.create(
        nombre="Toto",
        especie="perro",
        tamano="mediano",
        estado=FichaAnimal.Estado.EN_TRANSITO,
        es_privada=False,
        cuidador=lucia,
    )
    hoy = timezone.localdate()
    Alojamiento.objects.create(
        ficha=ficha,
        hogar=lucia.perfil_transito,
        fecha_ingreso=hoy - timedelta(days=20),
        fecha_fin_prevista=hoy + timedelta(days=2),
    )

    salida = ejecutar()

    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_ADOPCION
    assert "avisados 1 · publicados 1 · con error 0" in salida


def test_sin_nada_que_procesar_no_escribe():
    assert ejecutar() == ""


def test_con_mas_detalle_muestra_el_resumen_aunque_no_haya_nada():
    assert "avisados 0 · publicados 0" in ejecutar("-v", "2")


def test_muestra_los_errores():
    with mock.patch.object(
        vencimiento, "procesar_vencimientos", return_value=vencimiento.Resultado(con_error=2)
    ):
        salida = ejecutar()

    assert "con error 2" in salida


def test_esta_registrada_como_tarea_diaria():
    assert "procesar_vencimientos_transito" in tareas.DIARIAS
    assert "procesar_ausencias" in tareas.DIARIAS
