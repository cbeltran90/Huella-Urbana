import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Rol
from apps.fichas.models import FichaAnimal
from apps.notificaciones.models import Notificacion
from apps.publicaciones import moderacion
from apps.publicaciones.models import Publicacion
from apps.transito.models import Postulacion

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
def en_transito(ana):
    ficha = baker.make(
        FichaAnimal,
        especie="perro",
        nombre="Rex",
        estado=Estado.EN_TRANSITO,
        cuidador=ana,
        es_privada=False,
    )
    hacer_publicacion(ana, tipo=Publicacion.Tipo.TRANSITO, ficha=ficha)
    return ficha


def postular(ficha, usuario, estado=Postulacion.Estado.PENDIENTE):
    return Postulacion.objects.create(
        ficha=ficha,
        usuario=usuario,
        tipo=Postulacion.Tipo.ADOPCION,
        contacto="contacto",
        estado=estado,
    )


def avisos(usuario):
    return Notificacion.objects.filter(
        usuario=usuario, tipo=Notificacion.Tipo.RESULTADO_POSTULACION
    ).count()


def test_eliminar_la_publicacion_de_transito_no_descarta_las_postulaciones_de_adopcion(
    en_transito, beto, moderadora
):
    postulacion = postular(en_transito, beto)

    moderacion.eliminar_publicacion(en_transito.publicaciones.get(), moderadora)

    postulacion.refresh_from_db()
    assert postulacion.estado == Postulacion.Estado.PENDIENTE
    assert avisos(beto) == 0


def test_la_ficha_sigue_en_transito(en_transito, moderadora):
    moderacion.eliminar_publicacion(en_transito.publicaciones.get(), moderadora)

    en_transito.refresh_from_db()
    assert en_transito.estado == Estado.EN_TRANSITO


def test_no_se_toca_a_la_postulacion_elegida(en_transito, beto, moderadora):
    postulacion = postular(en_transito, beto, Postulacion.Estado.ELEGIDA)

    moderacion.eliminar_publicacion(en_transito.publicaciones.get(), moderadora)

    postulacion.refresh_from_db()
    assert postulacion.estado == Postulacion.Estado.ELEGIDA
    assert avisos(beto) == 0


def test_queda_en_el_registro_de_acciones(en_transito, moderadora):
    moderacion.eliminar_publicacion(en_transito.publicaciones.get(), moderadora)

    mensajes = LogEntry.objects.filter(
        content_type=ContentType.objects.get_for_model(FichaAnimal),
        object_id=str(en_transito.pk),
    ).values_list("change_message", flat=True)
    assert any("publicación de tránsito" in mensaje for mensaje in mensajes)


def test_eliminar_dos_veces_deja_una_sola_constancia(en_transito, moderadora):
    publicacion = en_transito.publicaciones.get()

    moderacion.eliminar_publicacion(publicacion, moderadora)
    moderacion.eliminar_publicacion(publicacion, moderadora)

    constancias = LogEntry.objects.filter(
        content_type=ContentType.objects.get_for_model(FichaAnimal),
        object_id=str(en_transito.pk),
    )
    assert constancias.count() == 1
