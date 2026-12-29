from datetime import date, timedelta

import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.cuentas.models import Domicilio, EstadoCuenta, Sancion, Usuario
from apps.fichas.models import FichaAnimal
from apps.notificaciones.models import Notificacion
from apps.publicaciones.models import Publicacion
from apps.transito import extension, relevo
from apps.transito.models import Alojamiento, PerfilTransito, Postulacion

CLAVE = "clave-de-prueba-1"
PUNTO = Point(-68.3040, -54.8025, srid=4326)
HOY = date(2026, 12, 19)

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )


@pytest.fixture
def lucia():
    usuario = crear_usuario("lucia")
    PerfilTransito.objects.create(
        usuario=usuario,
        especies_aceptadas="perro",
        tamano_maximo="grande",
        duracion_maxima_dias=30,
        cupo_declarado=3,
    )
    Domicilio.objects.create(usuario=usuario, ubicacion=PUNTO, ubicacion_desplazada=PUNTO)
    return usuario


def alojar(hogar, *, faltan=5):
    ficha = FichaAnimal.objects.create(
        nombre="Toto",
        especie="perro",
        tamano="mediano",
        estado=FichaAnimal.Estado.EN_TRANSITO,
        es_privada=False,
        cuidador=hogar,
    )
    Alojamiento.objects.create(
        ficha=ficha,
        hogar=hogar.perfil_transito,
        fecha_ingreso=HOY - timedelta(days=20),
        fecha_fin_prevista=HOY + timedelta(days=faltan),
        aviso_enviado_at=timezone.now(),
    )
    return ficha


def postular(usuario, ficha, estado=Postulacion.Estado.PENDIENTE, tipo=Postulacion.Tipo.ADOPCION):
    return Postulacion.objects.create(
        ficha=ficha, usuario=usuario, tipo=tipo, estado=estado, contacto="2901 444444"
    )


def extender(ficha, actor, dias_desde_hoy):
    return extension.extender_plazo(ficha, actor, HOY + timedelta(days=dias_desde_hoy), hoy=HOY)


# --- Quién puede ---


def test_el_hogar_a_cargo_puede_extender(lucia):
    assert extension.puede_extender(lucia, alojar(lucia)) is True


def test_mientras_busca_relevo_tambien_puede(lucia):
    ficha = alojar(lucia)
    relevo.buscar_relevo(ficha, lucia)

    assert extension.puede_extender(lucia, ficha) is True


def test_otros_no_pueden(lucia):
    ficha = alojar(lucia)

    assert extension.puede_extender(crear_usuario("carla"), ficha) is False
    assert extension.puede_extender(AnonymousUser(), ficha) is False


# --- En tránsito ---


def test_actualiza_la_fecha_reinicia_el_aviso_y_suma_una_extension(lucia):
    ficha = alojar(lucia, faltan=5)

    alojamiento = extender(ficha, lucia, 20)

    assert alojamiento.fecha_fin_prevista == HOY + timedelta(days=20)
    assert alojamiento.aviso_enviado_at is None
    assert alojamiento.extensiones == 1
    assert ficha.estado == FichaAnimal.Estado.EN_TRANSITO


def test_se_puede_extender_mas_de_una_vez(lucia):
    ficha = alojar(lucia, faltan=5)
    extender(ficha, lucia, 10)

    alojamiento = extender(ficha, lucia, 20)

    assert alojamiento.extensiones == 2


def test_hasta_la_duracion_maxima_contada_desde_hoy(lucia):
    alojamiento = extender(alojar(lucia), lucia, 30)

    assert alojamiento.fecha_fin_prevista == HOY + timedelta(days=30)


# --- Fechas inválidas ---


def test_una_fecha_que_supera_el_maximo_se_rechaza_con_la_fecha_maxima(lucia):
    ficha = alojar(lucia)

    with pytest.raises(extension.ExtensionNoPermitida) as error:
        extender(ficha, lucia, 31)

    assert str(error.value) == f"La fecha no puede superar el {HOY + timedelta(days=30):%d/%m/%Y}."


def test_una_fecha_que_no_es_posterior_a_la_actual_se_rechaza(lucia):
    ficha = alojar(lucia, faltan=5)

    with pytest.raises(extension.ExtensionNoPermitida, match="tiene que ser posterior"):
        extender(ficha, lucia, 5)


def test_con_el_plazo_vencido_la_fecha_tiene_que_ser_posterior_a_hoy(lucia):
    ficha = alojar(lucia, faltan=-3)

    with pytest.raises(extension.ExtensionNoPermitida, match="tiene que ser posterior"):
        extender(ficha, lucia, 0)
    assert extender(ficha, lucia, 1).fecha_fin_prevista == HOY + timedelta(days=1)


def test_sin_margen_no_se_puede_extender(lucia):
    ficha = alojar(lucia, faltan=30)

    with pytest.raises(extension.ExtensionNoPermitida, match="duración máxima"):
        extender(ficha, lucia, 31)


def test_si_se_rechaza_no_cambia_nada(lucia):
    ficha = alojar(lucia, faltan=5)

    with pytest.raises(extension.ExtensionNoPermitida):
        extender(ficha, lucia, 40)
    alojamiento = Alojamiento.objects.get(ficha=ficha)
    assert alojamiento.fecha_fin_prevista == HOY + timedelta(days=5)
    assert alojamiento.extensiones == 0


# --- Buscando relevo (en adopción) ---


def test_si_estaba_en_adopcion_vuelve_a_transito_con_su_publicacion(lucia):
    ficha = alojar(lucia)
    relevo.buscar_relevo(ficha, lucia)

    extender(ficha, lucia, 20)

    assert ficha.estado == FichaAnimal.Estado.EN_TRANSITO
    adopcion = Publicacion.objects.get(ficha=ficha, tipo=Publicacion.Tipo.ADOPCION)
    assert adopcion.estado != Publicacion.Estado.VIGENTE
    transito = Publicacion.objects.get(ficha=ficha, tipo=Publicacion.Tipo.TRANSITO)
    assert transito.estado == Publicacion.Estado.VIGENTE


def test_descarta_las_de_transito_pendientes_y_avisa_a_esos_postulantes(lucia):
    ficha = alojar(lucia)
    relevo.buscar_relevo(ficha, lucia)
    ana = crear_usuario("ana")
    pendiente = postular(ana, ficha, tipo=Postulacion.Tipo.TRANSITO)

    extender(ficha, lucia, 20)

    pendiente.refresh_from_db()
    assert pendiente.estado == Postulacion.Estado.DESCARTADA
    aviso = Notificacion.objects.get(usuario=ana)
    assert aviso.tipo == Notificacion.Tipo.RESULTADO_POSTULACION
    assert aviso.titulo == "La búsqueda de Toto se canceló"
    assert aviso.ficha == ficha


def test_las_postulaciones_para_adoptar_siguen_vigentes(lucia):
    ficha = alojar(lucia)
    relevo.buscar_relevo(ficha, lucia)
    ana = crear_usuario("ana")
    para_adoptar = postular(ana, ficha)

    extender(ficha, lucia, 20)

    para_adoptar.refresh_from_db()
    assert para_adoptar.estado == Postulacion.Estado.PENDIENTE
    assert not Notificacion.objects.filter(
        usuario=ana, tipo=Notificacion.Tipo.RESULTADO_POSTULACION
    ).exists()


def test_en_transito_no_toca_las_postulaciones_ni_publica(lucia):
    ficha = alojar(lucia)

    extender(ficha, lucia, 20)

    assert not Publicacion.objects.filter(ficha=ficha).exists()
    assert not Notificacion.objects.filter(tipo=Notificacion.Tipo.RESULTADO_POSTULACION).exists()


# --- Extensiones ---


def test_si_ya_se_eligio_a_alguien_no_se_puede(lucia):
    ficha = alojar(lucia)
    relevo.buscar_relevo(ficha, lucia)
    postular(crear_usuario("ana"), ficha, estado=Postulacion.Estado.ELEGIDA)

    with pytest.raises(extension.ExtensionNoPermitida) as error:
        extender(ficha, lucia, 20)

    assert str(error.value) == extension.MENSAJE_YA_ELEGIDO
    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_ADOPCION


def test_otro_usuario_no_cambia_nada(lucia):
    ficha = alojar(lucia)

    with pytest.raises(extension.ExtensionNoPermitida, match="Solo el hogar"):
        extender(ficha, crear_usuario("carla"), 20)


def test_un_hogar_suspendido_no_puede(lucia):
    ficha = alojar(lucia)
    Sancion.objects.create(
        usuario=lucia,
        email_hash="hash",
        tipo=Sancion.Tipo.TEMPORAL,
        motivo="Prueba",
        fin=timezone.now() + timedelta(days=7),
    )

    with pytest.raises(extension.ExtensionNoPermitida):
        extender(ficha, lucia, 20)


def test_sin_alojamiento_abierto_no_se_puede(lucia):
    ficha = alojar(lucia)
    Alojamiento.objects.filter(ficha=ficha).update(fecha_fin_real=HOY)

    with pytest.raises(extension.ExtensionNoPermitida):
        extender(ficha, lucia, 20)
