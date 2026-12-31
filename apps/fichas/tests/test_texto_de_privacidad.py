import pytest
from django.urls import reverse
from model_bakery import baker

from apps.fichas.models import FichaAnimal

pytestmark = pytest.mark.django_db

PRIVADA = "La ficha es privada"
PUBLICA = "La ficha es pública"
FALSO = "solo la ves vos"


def test_la_ficha_nueva_explica_quien_la_ve(entrar, ana):
    contenido = entrar(ana).get(reverse("fichas:nueva")).content.decode()

    assert PRIVADA in contenido
    assert "los moderadores" in contenido
    assert "hallazgo parecido" in contenido
    assert FALSO not in contenido


def test_editar_una_ficha_privada_explica_quien_la_ve(entrar, ana):
    ficha = baker.make(FichaAnimal, responsable=ana, es_privada=True)

    contenido = entrar(ana).get(reverse("fichas:editar", args=[ficha.pk])).content.decode()

    assert PRIVADA in contenido
    assert PUBLICA not in contenido
    assert FALSO not in contenido


def test_editar_una_ficha_publica_dice_que_es_publica(entrar, ana):
    ficha = baker.make(FichaAnimal, responsable=ana, es_privada=False)

    contenido = entrar(ana).get(reverse("fichas:editar", args=[ficha.pk])).content.decode()

    assert PUBLICA in contenido
    assert PRIVADA not in contenido
    assert FALSO not in contenido
