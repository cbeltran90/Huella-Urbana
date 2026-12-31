from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker

from apps.adopcion.models import Adopcion
from apps.fichas import oferta
from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.notificaciones.models import Notificacion
from apps.publicaciones import ubicacion
from apps.publicaciones.models import Publicacion
from apps.transito.models import Alojamiento, PerfilTransito, Postulacion

from .conftest import DOMICILIO

pytestmark = pytest.mark.django_db

Estado = FichaAnimal.Estado


@pytest.fixture
def registrada(ana):
    ficha = baker.make(
        FichaAnimal, especie="perro", nombre="Rex", responsable=ana, estado=Estado.REGISTRADO
    )
    baker.make(Fotografia, ficha=ficha, archivo="fichas/registrada.jpg")
    return ficha


@pytest.fixture
def en_adopcion(ana, con_domicilio):
    ficha = baker.make(
        FichaAnimal, especie="perro", nombre="Rex", responsable=ana, estado=Estado.REGISTRADO
    )
    baker.make(Fotografia, ficha=ficha, archivo="fichas/en_adopcion.jpg")
    oferta.ofrecer_en_adopcion(ficha, ana, descripcion="Es muy bueno")
    return ficha


def postular(ficha, usuario, estado=Postulacion.Estado.PENDIENTE):
    return Postulacion.objects.create(
        ficha=ficha,
        usuario=usuario,
        tipo=Postulacion.Tipo.ADOPCION,
        contacto="contacto",
        estado=estado,
    )


# ---------------------------------------------------------------- ofrecer
def test_ofrecer_pasa_a_adopcion_deja_a_cargo_y_publica(registrada, ana, con_domicilio):
    publicacion = oferta.ofrecer_en_adopcion(registrada, ana, descripcion="Es muy bueno")

    registrada.refresh_from_db()
    assert registrada.estado == Estado.EN_ADOPCION
    assert registrada.cuidador == ana
    assert registrada.responsable == ana
    assert not registrada.es_privada
    assert publicacion.tipo == Publicacion.Tipo.ADOPCION
    assert publicacion.ficha == registrada
    assert publicacion.estado == Publicacion.Estado.VIGENTE


def test_solo_el_responsable_puede_ofrecer(registrada, beto, con_domicilio):
    with pytest.raises(oferta.OfertaNoPermitida):
        oferta.ofrecer_en_adopcion(registrada, beto)

    registrada.refresh_from_db()
    assert registrada.estado == Estado.REGISTRADO


def test_no_se_ofrece_una_ficha_que_no_esta_registrada(registrada, ana, con_domicilio):
    registrada.estado = Estado.SIN_RESPONSABLE
    registrada.save(update_fields=["estado"])

    with pytest.raises(oferta.OfertaNoPermitida):
        oferta.ofrecer_en_adopcion(registrada, ana)


def test_no_se_ofrece_una_mascota_adoptada(registrada, ana, beto, con_domicilio):
    Adopcion.objects.create(ficha=registrada, adoptante=ana)

    with pytest.raises(oferta.OfertaNoPermitida):
        oferta.ofrecer_en_adopcion(registrada, ana)


def test_sin_domicilio_y_sin_punto_no_se_ofrece(registrada, ana):
    with pytest.raises(oferta.OfertaNoPermitida, match="ubicación"):
        oferta.ofrecer_en_adopcion(registrada, ana)

    registrada.refresh_from_db()
    assert registrada.estado == Estado.REGISTRADO


def test_sin_domicilio_con_punto_lo_registra(registrada, ana):
    oferta.ofrecer_en_adopcion(registrada, ana, punto=DOMICILIO)

    registrada.refresh_from_db()
    assert registrada.estado == Estado.EN_ADOPCION
    assert ubicacion.punto_de_domicilio(ana) is not None


# ---------------------------------------------------------------- retirar
def test_retirar_vuelve_a_registrada_y_resuelve_la_publicacion(en_adopcion, ana):
    oferta.retirar_de_adopcion(en_adopcion, ana)

    en_adopcion.refresh_from_db()
    assert en_adopcion.estado == Estado.REGISTRADO
    assert en_adopcion.cuidador is None
    assert en_adopcion.publicaciones.get().estado == Publicacion.Estado.RESUELTA


def test_retirar_descarta_las_postulaciones_y_avisa(en_adopcion, ana, beto):
    postulacion = postular(en_adopcion, beto)

    descartadas = oferta.retirar_de_adopcion(en_adopcion, ana)

    postulacion.refresh_from_db()
    assert descartadas == 1
    assert postulacion.estado == Postulacion.Estado.DESCARTADA
    assert Notificacion.objects.filter(
        usuario=beto, tipo=Notificacion.Tipo.RESULTADO_POSTULACION
    ).exists()


def test_no_se_retira_si_ya_hay_adoptante_elegido(en_adopcion, ana, beto):
    postular(en_adopcion, beto, Postulacion.Estado.ELEGIDA)

    with pytest.raises(oferta.OfertaNoPermitida, match="se eligió"):
        oferta.retirar_de_adopcion(en_adopcion, ana)

    en_adopcion.refresh_from_db()
    assert en_adopcion.estado == Estado.EN_ADOPCION


def test_no_se_retira_si_esta_en_un_hogar(en_adopcion, ana, beto):
    hogar = PerfilTransito.objects.create(
        usuario=beto,
        especies_aceptadas="perro",
        tamano_maximo="mediano",
        duracion_maxima_dias=30,
        cupo_declarado=2,
    )
    Alojamiento.objects.create(
        ficha=en_adopcion,
        hogar=hogar,
        fecha_fin_prevista=timezone.localdate() + timedelta(days=30),
    )

    with pytest.raises(oferta.OfertaNoPermitida, match="hogar de tránsito"):
        oferta.retirar_de_adopcion(en_adopcion, ana)


def test_solo_quien_la_ofrecio_puede_retirarla(en_adopcion, beto):
    with pytest.raises(oferta.OfertaNoPermitida):
        oferta.retirar_de_adopcion(en_adopcion, beto)


# ---------------------------------------------------------------- vistas
def test_la_ficha_ofrece_el_boton_solo_a_su_responsable(entrar, registrada, ana, beto):
    url = reverse("fichas:detalle", args=[registrada.pk])
    registrada.es_privada = False
    registrada.save(update_fields=["es_privada"])

    assert "Ofrecer en adopción" in entrar(ana).get(url).content.decode()
    assert "Ofrecer en adopción" not in entrar(beto).get(url).content.decode()


def test_la_ficha_en_adopcion_ofrece_retirar(entrar, en_adopcion, ana):
    url = reverse("fichas:detalle", args=[en_adopcion.pk])

    assert "Retirar de adopción" in entrar(ana).get(url).content.decode()


def test_la_vista_ofrecer_publica(entrar, registrada, ana, con_domicilio):
    url = reverse("fichas:ofrecer", args=[registrada.pk])

    assert entrar(ana).get(url).status_code == 200
    respuesta = entrar(ana).post(url, {"descripcion": "Es muy bueno"})

    assert respuesta.status_code == 302
    registrada.refresh_from_db()
    assert registrada.estado == Estado.EN_ADOPCION


def test_la_vista_ofrecer_pide_ubicacion_si_no_hay_domicilio(entrar, registrada, ana):
    url = reverse("fichas:ofrecer", args=[registrada.pk])

    respuesta = entrar(ana).post(url, {"descripcion": "Es muy bueno"})

    assert respuesta.status_code == 200
    registrada.refresh_from_db()
    assert registrada.estado == Estado.REGISTRADO


def test_la_vista_ofrecer_rechaza_a_otra_persona(entrar, registrada, beto):
    registrada.es_privada = False
    registrada.save(update_fields=["es_privada"])
    url = reverse("fichas:ofrecer", args=[registrada.pk])

    assert entrar(beto).post(url, {}).status_code == 403


def test_la_vista_ofrecer_oculta_una_ficha_privada_ajena(entrar, registrada, beto):
    url = reverse("fichas:ofrecer", args=[registrada.pk])

    assert entrar(beto).post(url, {}).status_code == 404


def test_la_vista_retirar_confirma_y_retira(entrar, en_adopcion, ana):
    url = reverse("fichas:retirar_adopcion", args=[en_adopcion.pk])

    assert entrar(ana).get(url).status_code == 200
    assert entrar(ana).post(url).status_code == 302

    en_adopcion.refresh_from_db()
    assert en_adopcion.estado == Estado.REGISTRADO
