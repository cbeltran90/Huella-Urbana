import pytest
from django.contrib.auth.models import AnonymousUser

from apps.cuentas.eliminacion import eliminar_cuenta
from apps.favoritos import servicios
from apps.favoritos.models import Favorito
from apps.fichas.fusion import fusionar_fichas
from apps.fichas.models import FichaAnimal
from apps.fichas.servicios import cambiar_estado
from apps.notificaciones.models import Notificacion

from .conftest import hacer_ficha

Estado = FichaAnimal.Estado

pytestmark = pytest.mark.django_db


# Marcar y desmarcar


@pytest.mark.parametrize("estado", [Estado.EN_ADOPCION, Estado.EN_TRANSITO])
def test_se_marca_una_ficha_disponible(ana, estado):
    ficha = hacer_ficha(estado=estado)

    servicios.marcar(ana, ficha)

    assert servicios.es_favorita(ana, ficha)


@pytest.mark.parametrize("estado", [Estado.REGISTRADO, Estado.SIN_RESPONSABLE])
def test_no_se_marca_una_ficha_que_no_esta_disponible(ana, estado):
    ficha = hacer_ficha(estado=estado)

    with pytest.raises(servicios.FavoritoNoPermitido):
        servicios.marcar(ana, ficha)

    assert not Favorito.objects.exists()


def test_no_se_marca_una_ficha_privada_ajena(ana):
    assert not servicios.puede_marcar(ana, hacer_ficha(es_privada=True))


@pytest.mark.parametrize("rol", ["responsable", "cuidador"])
def test_no_se_marca_una_mascota_a_cargo_propio(ana, rol):
    assert not servicios.puede_marcar(ana, hacer_ficha(**{rol: ana}))


def test_un_visitante_no_marca():
    ficha = hacer_ficha()

    assert not servicios.puede_marcar(AnonymousUser(), ficha)
    assert not servicios.es_favorita(AnonymousUser(), ficha)


def test_marcar_dos_veces_no_repite(ana):
    ficha = hacer_ficha()

    servicios.marcar(ana, ficha)
    servicios.marcar(ana, ficha)

    assert Favorito.objects.count() == 1


def test_se_desmarca_aunque_ya_no_este_disponible(ana, beto):
    ficha = hacer_ficha()
    servicios.marcar(ana, ficha)
    servicios.marcar(beto, ficha)
    cambiar_estado(ficha, Estado.REGISTRADO, actor=None)

    servicios.desmarcar(ana, ficha)

    assert not servicios.es_favorita(ana, ficha)
    assert servicios.es_favorita(beto, ficha)


# El aviso cuando cambia de estado


@pytest.mark.parametrize(
    ("origen", "destino", "titulo"),
    [
        (Estado.EN_ADOPCION, Estado.EN_TRANSITO, "Lola está en un hogar de tránsito"),
        (Estado.EN_ADOPCION, Estado.REGISTRADO, "Lola ya no está en adopción"),
        (Estado.EN_TRANSITO, Estado.EN_ADOPCION, "Lola está en adopción"),
    ],
)
def test_avisa_cuando_la_ficha_cambia_de_estado(
    ana, django_capture_on_commit_callbacks, origen, destino, titulo
):
    ficha = hacer_ficha(estado=origen)
    servicios.marcar(ana, ficha)

    with django_capture_on_commit_callbacks(execute=True):
        cambiar_estado(ficha, destino, actor=None)

    aviso = Notificacion.objects.get()
    assert (aviso.usuario, aviso.ficha) == (ana, ficha)
    assert aviso.tipo == Notificacion.Tipo.FAVORITO
    assert aviso.titulo == titulo


def test_sin_marcar_o_desmarcada_no_avisa(ana, beto, django_capture_on_commit_callbacks):
    ficha = hacer_ficha()
    servicios.marcar(ana, ficha)
    servicios.desmarcar(ana, ficha)
    servicios.marcar(beto, hacer_ficha(nombre="Otra"))

    with django_capture_on_commit_callbacks(execute=True):
        cambiar_estado(ficha, Estado.EN_TRANSITO, actor=None)

    assert not Notificacion.objects.exists()


def test_no_avisa_a_quien_hizo_el_cambio_ni_a_quien_la_recibe(
    ana, beto, django_capture_on_commit_callbacks
):
    ficha = hacer_ficha()
    servicios.marcar(ana, ficha)
    servicios.marcar(beto, ficha)

    with django_capture_on_commit_callbacks(execute=True):
        cambiar_estado(ficha, Estado.REGISTRADO, actor=beto, cambios={"responsable": ana})

    assert not Notificacion.objects.exists()


def test_si_falla_el_aviso_el_cambio_queda(ana, monkeypatch, django_capture_on_commit_callbacks):
    ficha = hacer_ficha()
    servicios.marcar(ana, ficha)

    def falla(*args, **kwargs):
        raise RuntimeError

    monkeypatch.setattr(servicios, "notificar", falla)
    with django_capture_on_commit_callbacks(execute=True):
        cambiar_estado(ficha, Estado.EN_TRANSITO, actor=None)

    ficha.refresh_from_db()
    assert ficha.estado == Estado.EN_TRANSITO


# Fusión de fichas y eliminación de la cuenta


def test_al_fusionar_los_favoritos_pasan_sin_repetirse(ana, beto):
    principal = hacer_ficha()
    sobrante = hacer_ficha()
    servicios.marcar(ana, principal)
    servicios.marcar(ana, sobrante)
    servicios.marcar(beto, sobrante)

    fusionar_fichas(principal, sobrante)

    assert not Favorito.objects.filter(ficha=sobrante).exists()
    assert set(principal.favoritos.values_list("usuario", flat=True)) == {ana.pk, beto.pk}


def test_al_eliminar_la_cuenta_se_borran_solo_sus_favoritos(ana, beto):
    ficha = hacer_ficha()
    servicios.marcar(ana, ficha)
    servicios.marcar(beto, ficha)

    eliminar_cuenta(ana)

    assert Favorito.objects.get().usuario == beto
