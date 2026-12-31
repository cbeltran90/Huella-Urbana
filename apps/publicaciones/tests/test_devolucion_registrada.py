import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Rol
from apps.fichas import devolucion
from apps.fichas.models import FichaAnimal
from apps.transito.models import Postulacion

pytestmark = pytest.mark.django_db


@pytest.fixture
def moderador(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com",
        "Moderador",
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=Rol.MODERADOR,
    )


@pytest.fixture
def en_adopcion(ana):
    return baker.make(
        FichaAnimal,
        especie="perro",
        nombre="Rex",
        estado=FichaAnimal.Estado.EN_ADOPCION,
        cuidador=ana,
    )


def mensajes_de(ficha):
    return list(
        LogEntry.objects.filter(
            content_type=ContentType.objects.get_for_model(FichaAnimal),
            object_id=str(ficha.pk),
        ).values_list("change_message", flat=True)
    )


def test_devolver_con_una_cuenta_queda_en_el_registro(en_adopcion, moderador, beto):
    Postulacion.objects.create(
        ficha=en_adopcion, usuario=beto, tipo=Postulacion.Tipo.ADOPCION, contacto="c"
    )

    devolucion.devolver_a_registrado(en_adopcion, moderador, responsable=beto)

    [mensaje] = mensajes_de(en_adopcion)
    assert "Devuelta a «registrado»" in mensaje
    assert str(beto) in mensaje
    assert "Postulaciones descartadas: 1" in mensaje


def test_devolver_con_un_contacto_queda_en_el_registro(en_adopcion, moderador):
    devolucion.devolver_a_registrado(en_adopcion, moderador, contacto="2901 555 0000")

    [mensaje] = mensajes_de(en_adopcion)
    assert "2901 555 0000" in mensaje


def test_si_no_se_puede_devolver_no_queda_nada(en_adopcion, ana, beto):
    with pytest.raises(devolucion.DevolucionNoPermitida):
        devolucion.devolver_a_registrado(en_adopcion, ana, responsable=beto)

    assert mensajes_de(en_adopcion) == []
