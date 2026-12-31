"""Eliminar la publicación de una adopción desde moderación (CU-45, extensión 5A)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Rol
from apps.fichas import oferta
from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.moderacion import reportes
from apps.moderacion import resolucion as resolucion_de_reportes
from apps.moderacion.models import ReporteModeracion
from apps.notificaciones.models import Notificacion
from apps.publicaciones import moderacion
from apps.publicaciones.models import Publicacion
from apps.transito.models import Alojamiento, PerfilTransito, Postulacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Estado = FichaAnimal.Estado


@pytest.fixture
def moderadora(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com",
        "Moderadora",
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=Rol.MODERADOR,
    )


@pytest.fixture
def en_adopcion(ana, con_domicilio):
    ficha = baker.make(
        FichaAnimal, especie="perro", nombre="Rex", responsable=ana, estado=Estado.REGISTRADO
    )
    baker.make(Fotografia, ficha=ficha, archivo="fichas/en_adopcion.jpg")
    oferta.ofrecer_en_adopcion(ficha, ana, descripcion="Es muy bueno")
    return ficha


def publicacion_de(ficha):
    return ficha.publicaciones.get(tipo=Publicacion.Tipo.ADOPCION)


def postular(ficha, usuario, estado=Postulacion.Estado.PENDIENTE):
    return Postulacion.objects.create(
        ficha=ficha,
        usuario=usuario,
        tipo=Postulacion.Tipo.ADOPCION,
        contacto="contacto",
        estado=estado,
    )


def avisos_a(usuario):
    return Notificacion.objects.filter(
        usuario=usuario, tipo=Notificacion.Tipo.RESULTADO_POSTULACION
    ).count()


def test_caso_simple_vuelve_a_registrado_descarta_y_avisa(en_adopcion, ana, beto, moderadora):
    pendiente = postular(en_adopcion, beto)

    assert moderacion.eliminar_publicacion(publicacion_de(en_adopcion), moderadora) is True

    en_adopcion.refresh_from_db()
    pendiente.refresh_from_db()
    assert en_adopcion.estado == Estado.REGISTRADO
    assert en_adopcion.responsable == ana
    assert en_adopcion.cuidador is None
    assert pendiente.estado == Postulacion.Estado.DESCARTADA
    assert avisos_a(beto) == 1
    # La publicación queda eliminada: no pasa a «resuelta».
    assert publicacion_de(en_adopcion).estado == Publicacion.Estado.ELIMINADA


def test_con_una_estadia_abierta_la_ficha_no_cambia_de_estado(en_adopcion, ana, beto, moderadora):
    hogar = baker.make(
        PerfilTransito,
        usuario=ana,
        cupo_declarado=2,
    )
    Alojamiento.objects.create(
        ficha=en_adopcion,
        hogar=hogar,
        fecha_fin_prevista=timezone.localdate() + timedelta(days=30),
    )
    pendiente = postular(en_adopcion, beto)

    moderacion.eliminar_publicacion(publicacion_de(en_adopcion), moderadora)

    en_adopcion.refresh_from_db()
    pendiente.refresh_from_db()
    assert en_adopcion.estado == Estado.EN_ADOPCION
    assert Alojamiento.objects.get(ficha=en_adopcion).fecha_fin_real is None
    assert pendiente.estado == Postulacion.Estado.DESCARTADA
    assert avisos_a(beto) == 1


def test_con_una_postulacion_elegida_no_se_la_descarta(en_adopcion, beto, moderadora):
    elegida = postular(en_adopcion, beto, Postulacion.Estado.ELEGIDA)
    otra = postular(en_adopcion, en_adopcion.responsable)

    moderacion.eliminar_publicacion(publicacion_de(en_adopcion), moderadora)

    en_adopcion.refresh_from_db()
    elegida.refresh_from_db()
    otra.refresh_from_db()
    assert en_adopcion.estado == Estado.EN_ADOPCION
    assert elegida.estado == Postulacion.Estado.ELEGIDA
    assert otra.estado == Postulacion.Estado.DESCARTADA


def test_sin_responsable_la_ficha_sigue_en_adopcion(ana, beto, moderadora):
    ficha = baker.make(
        FichaAnimal,
        especie="perro",
        responsable=None,
        cuidador=ana,
        estado=Estado.EN_ADOPCION,
        sin_responsable_desde=timezone.now() - timedelta(days=40),
    )
    publicacion = hacer_publicacion(ana, tipo=Publicacion.Tipo.ADOPCION, ficha=ficha)
    pendiente = postular(ficha, beto)

    moderacion.eliminar_publicacion(publicacion, moderadora)

    ficha.refresh_from_db()
    pendiente.refresh_from_db()
    assert ficha.estado == Estado.EN_ADOPCION
    assert ficha.sin_responsable_desde is not None
    assert pendiente.estado == Postulacion.Estado.DESCARTADA


def test_eliminar_dos_veces_no_avisa_dos_veces(en_adopcion, beto, moderadora):
    postular(en_adopcion, beto)
    publicacion = publicacion_de(en_adopcion)

    assert moderacion.eliminar_publicacion(publicacion, moderadora) is True
    assert moderacion.eliminar_publicacion(publicacion, moderadora) is False

    assert avisos_a(beto) == 1


def test_si_la_ficha_ya_no_estaba_en_adopcion_no_se_toca(ana, moderadora):
    ficha = baker.make(FichaAnimal, especie="perro", responsable=ana, estado=Estado.REGISTRADO)
    publicacion = hacer_publicacion(ana, tipo=Publicacion.Tipo.ADOPCION, ficha=ficha)

    assert moderacion.eliminar_publicacion(publicacion, moderadora) is True

    ficha.refresh_from_db()
    assert ficha.estado == Estado.REGISTRADO


def test_eliminar_otro_tipo_de_publicacion_no_toca_la_ficha(en_adopcion, ana, moderadora):
    extravio = hacer_publicacion(ana, tipo=Publicacion.Tipo.EXTRAVIO, ficha=en_adopcion)

    moderacion.eliminar_publicacion(extravio, moderadora)

    en_adopcion.refresh_from_db()
    assert en_adopcion.estado == Estado.EN_ADOPCION


def test_al_resolver_un_reporte_tambien_vuelve_a_registrado(en_adopcion, beto, moderadora):
    reporte = reportes.reportar(beto, publicacion_de(en_adopcion), ReporteModeracion.Motivo.FALSO)

    resolucion_de_reportes.resolver_reporte(reporte, moderadora, eliminar=True)

    en_adopcion.refresh_from_db()
    assert en_adopcion.estado == Estado.REGISTRADO
