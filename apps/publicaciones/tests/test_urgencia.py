import pytest
from django.urls import reverse
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Rol
from apps.fichas.models import FichaAnimal
from apps.fichas.servicios import cambiar_estado
from apps.publicaciones import listados, urgente
from apps.publicaciones.models import Publicacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Tipo = Publicacion.Tipo


@pytest.fixture
def moderador(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com",
        "Mod",
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=Rol.MODERADOR,
    )


@pytest.fixture
def adopcion(ana):
    """Ana tiene a su cargo una mascota en adopción, con su publicación vigente."""
    ficha = baker.make(
        FichaAnimal, especie="perro", estado=FichaAnimal.Estado.EN_ADOPCION, cuidador=ana
    )
    return hacer_publicacion(ana, tipo=Tipo.ADOPCION, ficha=ficha)


def test_quien_la_tiene_a_cargo_puede_marcarla(adopcion, ana):
    assert urgente.puede_marcar(ana, adopcion)


def test_otra_persona_no_puede(adopcion, beto):
    assert not urgente.puede_marcar(beto, adopcion)
    with pytest.raises(PermissionError):
        urgente.marcar(adopcion, beto, urgente=True)


def test_si_nadie_la_tiene_a_cargo_decide_un_moderador(adopcion, ana, moderador):
    ficha = adopcion.ficha
    ficha.cuidador = None
    ficha.save(update_fields=["cuidador"])

    assert urgente.puede_marcar(moderador, adopcion)
    assert not urgente.puede_marcar(ana, adopcion)


def test_si_el_responsable_no_la_tiene_a_cargo_decide_el_cuidador(adopcion, ana, beto):
    adopcion.ficha.responsable = beto
    adopcion.ficha.save(update_fields=["responsable"])

    assert urgente.puede_marcar(ana, adopcion)
    assert not urgente.puede_marcar(beto, adopcion)


@pytest.mark.parametrize("tipo", [Tipo.EXTRAVIO, Tipo.HALLAZGO, Tipo.PELIGROSO])
def test_solo_adopcion_y_transito_llevan_etiqueta(ana, tipo):
    ficha = baker.make(FichaAnimal, especie="perro", responsable=ana)
    publicacion = hacer_publicacion(ana, tipo=tipo, ficha=ficha)

    assert not urgente.puede_marcar(ana, publicacion)


def test_una_publicacion_resuelta_no_se_marca(adopcion, ana):
    adopcion.estado = Publicacion.Estado.RESUELTA
    adopcion.save(update_fields=["estado"])

    assert not urgente.puede_marcar(ana, adopcion)


def test_se_marca_y_se_quita(adopcion, ana):
    urgente.marcar(adopcion, ana, urgente=True)
    adopcion.refresh_from_db()
    assert adopcion.etiqueta_urgente

    urgente.marcar(adopcion, ana, urgente=False)
    adopcion.refresh_from_db()
    assert not adopcion.etiqueta_urgente


def test_al_cambiar_de_custodia_la_etiqueta_se_retira(adopcion, ana, beto):
    urgente.marcar(adopcion, ana, urgente=True)

    cambiar_estado(
        adopcion.ficha,
        FichaAnimal.Estado.EN_TRANSITO,
        actor=ana,
        cambios={"cuidador": beto},
    )

    adopcion.refresh_from_db()
    assert adopcion.estado == Publicacion.Estado.RESUELTA
    assert not adopcion.etiqueta_urgente


def test_las_urgentes_salen_primero_en_disponibles(ana):
    vieja = hacer_publicacion(ana, tipo=Tipo.ADOPCION, etiqueta_urgente=True)
    nueva = hacer_publicacion(ana, tipo=Tipo.ADOPCION)

    assert list(listados.disponibles()) == [vieja, nueva]


def test_la_vista_marca_y_quita(entrar, adopcion, ana):
    url = reverse("publicaciones:urgencia", args=[adopcion.pk])

    assert entrar(ana).post(url, {"accion": "marcar"}).status_code == 302
    adopcion.refresh_from_db()
    assert adopcion.etiqueta_urgente

    entrar(ana).post(url, {"accion": "quitar"})
    adopcion.refresh_from_db()
    assert not adopcion.etiqueta_urgente


def test_la_vista_rechaza_a_quien_no_la_tiene_a_cargo(entrar, adopcion, beto):
    url = reverse("publicaciones:urgencia", args=[adopcion.pk])

    assert entrar(beto).post(url, {"accion": "marcar"}).status_code == 403
    adopcion.refresh_from_db()
    assert not adopcion.etiqueta_urgente


def test_el_detalle_ofrece_el_boton_solo_a_quien_corresponde(entrar, adopcion, ana, beto):
    url = reverse("publicaciones:detalle", args=[adopcion.pk])

    assert "Marcar como urgente" in entrar(ana).get(url).content.decode()
    assert "Marcar como urgente" not in entrar(beto).get(url).content.decode()


def test_el_detalle_muestra_la_etiqueta(client, adopcion, ana):
    urgente.marcar(adopcion, ana, urgente=True)

    respuesta = client.get(reverse("publicaciones:detalle", args=[adopcion.pk]))

    assert "Urgente" in respuesta.content.decode()
