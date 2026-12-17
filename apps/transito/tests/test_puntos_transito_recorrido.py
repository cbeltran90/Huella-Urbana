from datetime import timedelta

import pytest
from django.utils import timezone
from model_bakery import baker

from apps.adopcion import entrega
from apps.cuentas.models import EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.transito import ingreso
from apps.transito.models import Alojamiento, MovimientoPuntos, PerfilTransito, Postulacion

CLAVE = "clave-de-prueba-1"

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )


def crear_hogar(nombre):
    usuario = crear_usuario(nombre)
    PerfilTransito.objects.create(
        usuario=usuario,
        especies_aceptadas="perro",
        tamano_maximo="mediano",
        duracion_maxima_dias=30,
        cupo_declarado=2,
    )
    return usuario


def alojar(hogar, dias):
    """Mascota en tránsito en el hogar desde hace "dias" días."""
    hoy = timezone.localdate()
    ficha = baker.make(
        FichaAnimal, especie="perro", estado=FichaAnimal.Estado.EN_TRANSITO, cuidador=hogar
    )
    Alojamiento.objects.create(
        ficha=ficha,
        hogar=hogar.perfil_transito,
        fecha_ingreso=hoy - timedelta(days=dias),
        fecha_fin_prevista=hoy + timedelta(days=30),
    )
    return ficha


def puntos(hogar):
    return sum(m.puntos for m in MovimientoPuntos.objects.filter(hogar=hogar.perfil_transito))


def elegir_adoptante(ficha, usuario):
    Postulacion.objects.create(
        ficha=ficha,
        usuario=usuario,
        tipo=Postulacion.Tipo.ADOPCION,
        estado=Postulacion.Estado.ELEGIDA,
        contacto="2901 444444",
    )


def test_en_un_relevo_suma_el_hogar_anterior_y_no_el_nuevo():
    ana, beto = crear_hogar("ana"), crear_hogar("beto")
    ficha = alojar(ana, dias=10)

    ingreso.alojar_en_hogar(ficha, beto)

    assert puntos(ana) == 30
    assert puntos(beto) == 0
    anterior = Alojamiento.objects.get(hogar=ana.perfil_transito)
    assert anterior.motivo_fin == Alojamiento.MotivoFin.RELEVO


def test_un_relevo_antes_del_minimo_no_suma():
    ana, beto = crear_hogar("ana"), crear_hogar("beto")
    ficha = alojar(ana, dias=2)

    ingreso.alojar_en_hogar(ficha, beto)

    assert puntos(ana) == 0


def test_al_concretar_la_adopcion_suma_el_hogar_de_transito():
    ana, carla = crear_hogar("ana"), crear_usuario("carla")
    ficha = alojar(ana, dias=10)
    elegir_adoptante(ficha, carla)

    entrega.concretar_adopcion(ficha, ana)

    assert puntos(ana) == 30
    alojamiento = Alojamiento.objects.get(ficha=ficha)
    assert alojamiento.motivo_fin == Alojamiento.MotivoFin.ADOPCION


def test_una_adopcion_antes_del_minimo_no_suma():
    ana, carla = crear_hogar("ana"), crear_usuario("carla")
    ficha = alojar(ana, dias=3)
    elegir_adoptante(ficha, carla)

    entrega.concretar_adopcion(ficha, ana)

    assert puntos(ana) == 0
