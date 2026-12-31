import pytest
from django.urls import reverse
from model_bakery import baker

from apps.favoritos.models import Favorito
from apps.fichas import oferta
from apps.fichas.models import FichaAnimal
from apps.fichas.servicios import cambiar_estado
from apps.notificaciones.models import Notificacion

Estado = FichaAnimal.Estado

pytestmark = pytest.mark.django_db


def en_adopcion(**campos):
    """Una ficha pública que está en el circuito de adopción."""
    datos = {
        "nombre": "Lola",
        "especie": "perro",
        "estado": Estado.EN_ADOPCION,
        "es_privada": False,
        **campos,
    }
    return baker.make(FichaAnimal, **datos)


def test_al_salir_de_adopcion_la_ficha_vuelve_a_privada(ana):
    ficha = en_adopcion(responsable=ana, cuidador=ana)

    cambiar_estado(ficha, Estado.REGISTRADO, actor=ana)

    ficha.refresh_from_db()
    assert ficha.es_privada is True


def test_al_retirar_la_oferta_queda_privada_para_su_dueno(entrar, ana, beto):
    ficha = en_adopcion(responsable=ana, cuidador=ana)

    oferta.retirar_de_adopcion(ficha, ana)

    ficha.refresh_from_db()
    assert ficha.es_privada is True
    url = reverse("fichas:detalle", args=[ficha.pk])
    assert entrar(ana).get(url).status_code == 200
    assert entrar(beto).get(url).status_code == 404


def test_al_adoptarla_queda_privada_para_el_adoptante(entrar, ana, beto, carla):
    ficha = en_adopcion(responsable=None, cuidador=ana)

    cambiar_estado(ficha, Estado.REGISTRADO, actor=ana, cambios={"responsable": beto})

    url = reverse("fichas:detalle", args=[ficha.pk])
    assert entrar(beto).get(url).status_code == 200
    assert entrar(carla).get(url).status_code == 404


def test_un_hallazgo_confirmado_a_su_dueno_queda_privado(ana):
    ficha = en_adopcion(estado=Estado.SIN_RESPONSABLE, responsable=None, cuidador=None)

    cambiar_estado(ficha, Estado.REGISTRADO, actor=None, cambios={"responsable": ana})

    ficha.refresh_from_db()
    assert ficha.es_privada is True


def test_lo_que_pide_quien_llama_manda(ana):
    ficha = en_adopcion(responsable=ana, cuidador=ana)

    cambiar_estado(ficha, Estado.REGISTRADO, actor=ana, cambios={"es_privada": False})

    ficha.refresh_from_db()
    assert ficha.es_privada is False


def test_entrar_al_circuito_no_la_vuelve_privada(ana):
    ficha = baker.make(FichaAnimal, especie="perro", responsable=ana, es_privada=True)

    cambiar_estado(ficha, Estado.EN_ADOPCION, actor=ana, cambios={"es_privada": False})

    ficha.refresh_from_db()
    assert ficha.es_privada is False


def test_quien_la_tenia_de_favorita_recibe_el_aviso_pero_ya_no_la_ve(
    entrar, ana, carla, django_capture_on_commit_callbacks
):
    ficha = en_adopcion(responsable=ana, cuidador=ana)
    Favorito.objects.create(usuario=carla, ficha=ficha)

    with django_capture_on_commit_callbacks(execute=True):
        oferta.retirar_de_adopcion(ficha, ana)

    aviso = Notificacion.objects.get(usuario=carla)
    assert aviso.titulo == "Lola ya no está en adopción"
    contenido = entrar(carla).get(reverse("favoritos:mis_favoritas")).content.decode()
    assert "Lola" not in contenido
