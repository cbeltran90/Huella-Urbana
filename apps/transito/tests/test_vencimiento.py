from datetime import date, timedelta

import pytest
from constance.test import override_config
from django.contrib.gis.geos import Point

from apps.cuentas.models import Domicilio, EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.notificaciones.models import Notificacion
from apps.publicaciones.models import Publicacion
from apps.transito import vencimiento
from apps.transito.models import Alojamiento, PerfilTransito

CLAVE = "clave-de-prueba-1"
PUNTO = Point(-68.3040, -54.8025, srid=4326)
HOY = date(2026, 12, 19)

pytestmark = pytest.mark.django_db


def crear_hogar(nombre, *, con_domicilio=True):
    usuario = Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )
    PerfilTransito.objects.create(
        usuario=usuario,
        especies_aceptadas="perro",
        tamano_maximo="grande",
        duracion_maxima_dias=60,
        cupo_declarado=3,
    )
    if con_domicilio:
        Domicilio.objects.create(usuario=usuario, ubicacion=PUNTO, ubicacion_desplazada=PUNTO)
    return usuario


def alojar(hogar, *, faltan, ingreso_hace=20, nombre="Toto"):
    """Tránsito abierto que empezó hace 'ingreso_hace' días y termina en 'faltan' días."""
    ficha = FichaAnimal.objects.create(
        nombre=nombre,
        especie="perro",
        tamano="mediano",
        estado=FichaAnimal.Estado.EN_TRANSITO,
        es_privada=False,
        cuidador=hogar,
    )
    return Alojamiento.objects.create(
        ficha=ficha,
        hogar=hogar.perfil_transito,
        fecha_ingreso=HOY - timedelta(days=ingreso_hace),
        fecha_fin_prevista=HOY + timedelta(days=faltan),
    )


def avisos(usuario):
    return Notificacion.objects.filter(usuario=usuario, tipo=Notificacion.Tipo.VENCIMIENTO_PLAZO)


def estado(alojamiento):
    alojamiento.ficha.refresh_from_db()
    return alojamiento.ficha.estado


@pytest.fixture
def lucia():
    return crear_hogar("lucia")


# --- Aviso ---


def test_con_mas_de_diez_dias_no_hace_nada(lucia):
    alojamiento = alojar(lucia, faltan=11)

    resultado = vencimiento.procesar_vencimientos(HOY)

    assert not avisos(lucia).exists()
    assert estado(alojamiento) == FichaAnimal.Estado.EN_TRANSITO
    assert resultado == vencimiento.Resultado()


def test_a_diez_dias_avisa_al_hogar(lucia):
    alojamiento = alojar(lucia, faltan=10)

    resultado = vencimiento.procesar_vencimientos(HOY)

    aviso = avisos(lucia).get()
    assert aviso.ficha == alojamiento.ficha
    assert aviso.titulo == "Se acerca el fin del tránsito de Toto"
    assert alojamiento.fecha_fin_prevista.strftime("%d/%m/%Y") in aviso.mensaje
    alojamiento.refresh_from_db()
    assert alojamiento.aviso_enviado_at is not None
    assert estado(alojamiento) == FichaAnimal.Estado.EN_TRANSITO
    assert resultado.avisados == 1


def test_no_avisa_dos_veces(lucia):
    alojar(lucia, faltan=8)
    vencimiento.procesar_vencimientos(HOY)

    vencimiento.procesar_vencimientos(HOY + timedelta(days=1))

    assert avisos(lucia).count() == 1


# --- Publicación ---


def test_a_cinco_dias_publica_y_el_animal_sigue_en_el_hogar(lucia):
    alojamiento = alojar(lucia, faltan=5)

    resultado = vencimiento.procesar_vencimientos(HOY)

    assert estado(alojamiento) == FichaAnimal.Estado.EN_ADOPCION
    publicacion = Publicacion.objects.get(ficha=alojamiento.ficha, tipo=Publicacion.Tipo.ADOPCION)
    assert publicacion.autor == lucia
    alojamiento.refresh_from_db()
    assert alojamiento.fecha_fin_real is None
    assert resultado.publicados == 1


def test_si_no_se_habia_avisado_avisa_y_publica_el_mismo_dia(lucia):
    alojar(lucia, faltan=3)

    resultado = vencimiento.procesar_vencimientos(HOY)

    assert avisos(lucia).count() == 1
    assert resultado.avisados == 1
    assert resultado.publicados == 1


def test_se_pone_al_dia_con_un_plazo_ya_vencido(lucia):
    alojamiento = alojar(lucia, faltan=-2)

    vencimiento.procesar_vencimientos(HOY)

    assert avisos(lucia).count() == 1
    assert estado(alojamiento) == FichaAnimal.Estado.EN_ADOPCION


def test_correrlo_dos_veces_no_duplica_la_publicacion(lucia):
    alojamiento = alojar(lucia, faltan=4)
    vencimiento.procesar_vencimientos(HOY)

    resultado = vencimiento.procesar_vencimientos(HOY)

    assert Publicacion.objects.filter(ficha=alojamiento.ficha).count() == 1
    assert resultado == vencimiento.Resultado()


# --- Extensiones ---


def test_si_el_hogar_ya_la_devolvio_no_la_toca(lucia):
    alojamiento = alojar(lucia, faltan=3)
    FichaAnimal.objects.filter(pk=alojamiento.ficha_id).update(
        estado=FichaAnimal.Estado.EN_ADOPCION
    )

    vencimiento.procesar_vencimientos(HOY)

    assert not avisos(lucia).exists()
    assert not Publicacion.objects.filter(ficha=alojamiento.ficha).exists()


def test_un_alojamiento_cerrado_no_se_revisa(lucia):
    alojamiento = alojar(lucia, faltan=3)
    alojamiento.fecha_fin_real = HOY
    alojamiento.save()

    vencimiento.procesar_vencimientos(HOY)

    assert not avisos(lucia).exists()


def test_con_un_plazo_corto_espera_al_dia_siguiente_al_ingreso(lucia):
    alojamiento = alojar(lucia, faltan=3, ingreso_hace=0)

    vencimiento.procesar_vencimientos(HOY)
    assert not avisos(lucia).exists()

    vencimiento.procesar_vencimientos(HOY + timedelta(days=1))
    assert avisos(lucia).count() == 1
    assert estado(alojamiento) == FichaAnimal.Estado.EN_ADOPCION


@override_config(DIAS_AVISO_VENCIMIENTO=3, DIAS_PUBLICAR_VENCIMIENTO=1)
def test_los_dias_salen_de_los_parametros(lucia):
    alojamiento = alojar(lucia, faltan=3)

    vencimiento.procesar_vencimientos(HOY)

    assert avisos(lucia).count() == 1
    assert estado(alojamiento) == FichaAnimal.Estado.EN_TRANSITO


# --- Errores ---


def test_si_falla_la_publicacion_el_aviso_queda_y_sigue_con_las_demas(lucia):
    sin_domicilio = crear_hogar("romina", con_domicilio=False)
    fallida = alojar(sin_domicilio, faltan=2, nombre="Luna")
    buena = alojar(lucia, faltan=2)

    resultado = vencimiento.procesar_vencimientos(HOY)

    assert avisos(sin_domicilio).count() == 1
    assert estado(fallida) == FichaAnimal.Estado.EN_TRANSITO
    assert estado(buena) == FichaAnimal.Estado.EN_ADOPCION
    assert resultado.con_error == 1
    assert resultado.publicados == 1
