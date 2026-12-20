"""Casos de error y de permisos de las fichas (módulo B) que las demás pruebas no recorrían."""

import pytest
from django.contrib.admin.sites import site
from django.urls import reverse
from model_bakery import baker

from apps.adopcion.models import Adopcion
from apps.cuentas.servicios import DomicilioInvalido
from apps.fichas import devolucion, oferta, servicios
from apps.fichas.admin import FichaAnimalAdmin
from apps.fichas.declaracion import puede_declarar_adopcion
from apps.fichas.fusion import FusionNoPermitida, fusionar_fichas, motivo_de_bloqueo
from apps.fichas.models import FichaAnimal
from apps.imagenes.servicios import ImagenInvalida

pytestmark = pytest.mark.django_db

Estado = FichaAnimal.Estado


def hacer_ficha(**campos):
    datos = {"especie": "perro", "nombre": "Rex", "estado": Estado.REGISTRADO, "es_privada": False}
    return baker.make(FichaAnimal, **{**datos, **campos})


def fallar_con(error):
    def _funcion(*args, **kwargs):
        raise error

    return _funcion


# --- devolver a registrado (CU-56) ---


def test_devolver_rechaza_un_contacto_demasiado_largo(ana, moderador):
    ficha = hacer_ficha(estado=Estado.EN_ADOPCION, cuidador=ana)

    with pytest.raises(devolucion.DevolucionNoPermitida):
        devolucion.devolver_a_registrado(ficha, moderador, contacto="x" * 500)

    ficha.refresh_from_db()
    assert ficha.estado == Estado.EN_ADOPCION


def test_devolver_sin_responsable_ni_contacto_muestra_el_aviso(entrar, ana, moderador):
    ficha = hacer_ficha(estado=Estado.EN_ADOPCION, cuidador=ana)

    respuesta = entrar(moderador).post(reverse("fichas:devolver", args=[ficha.pk]), {})

    assert respuesta.status_code == 200
    assert "Indicá la cuenta del responsable" in respuesta.content.decode()
    ficha.refresh_from_db()
    assert ficha.estado == Estado.EN_ADOPCION


# --- registrar una ficha (CU-08) ---


def test_la_pantalla_de_ficha_nueva_se_muestra(entrar, ana):
    assert entrar(ana).get(reverse("fichas:nueva")).status_code == 200


# --- fusión de fichas (CU-46) ---


def test_una_ficha_adoptada_no_se_fusiona(ana, beto):
    principal = hacer_ficha(responsable=ana)
    adoptada = hacer_ficha(responsable=ana)
    Adopcion.objects.create(ficha=adoptada, adoptante=beto)

    assert "ya fue adoptada" in motivo_de_bloqueo(adoptada)
    with pytest.raises(FusionNoPermitida):
        fusionar_fichas(principal, adoptada)


def test_fusionar_una_ficha_consigo_misma_no_hace_nada(ana):
    ficha = hacer_ficha(responsable=ana)

    assert fusionar_fichas(ficha, ficha) == ficha


# --- ofrecer y retirar de adopción (CU-55) ---


@pytest.fixture
def registrada(ana):
    return hacer_ficha(responsable=ana)


def test_ofrecer_muestra_el_motivo_si_ya_no_se_puede(entrar, registrada, ana, monkeypatch):
    error = oferta.OfertaNoPermitida("Ya no se puede ofrecer esta mascota")
    monkeypatch.setattr(oferta, "ofrecer_en_adopcion", fallar_con(error))
    datos = {"latitud": -54.8, "longitud": -68.3, "descripcion": "Muy bueno"}

    respuesta = entrar(ana).post(reverse("fichas:ofrecer", args=[registrada.pk]), datos)

    assert respuesta.status_code == 200
    assert "Ya no se puede ofrecer esta mascota" in respuesta.content.decode()


def test_ofrecer_muestra_el_error_si_el_punto_esta_fuera_de_la_zona(
    entrar, registrada, ana, monkeypatch
):
    error = DomicilioInvalido("Ese punto queda fuera de la zona")
    monkeypatch.setattr(oferta, "ofrecer_en_adopcion", fallar_con(error))
    datos = {"latitud": 10, "longitud": 10, "descripcion": "Muy bueno"}

    respuesta = entrar(ana).post(reverse("fichas:ofrecer", args=[registrada.pk]), datos)

    assert respuesta.status_code == 200
    assert "Ese punto queda fuera de la zona" in respuesta.content.decode()


def test_solo_el_responsable_entra_a_retirar_de_adopcion(entrar, ana, beto):
    ficha = hacer_ficha(estado=Estado.EN_ADOPCION, responsable=ana, cuidador=ana)

    respuesta = entrar(beto).get(reverse("fichas:retirar_adopcion", args=[ficha.pk]))

    assert respuesta.status_code == 403


# --- quedarse con el animal (CU-15) ---


def test_con_una_adopcion_registrada_ya_no_se_puede_declarar(ana, beto):
    ficha = hacer_ficha(estado=Estado.SIN_RESPONSABLE, cuidador=ana)
    assert puede_declarar_adopcion(ana, ficha)

    Adopcion.objects.create(ficha=ficha, adoptante=beto)

    assert not puede_declarar_adopcion(ana, ficha)


# --- editar una ficha (CU-64) ---


def test_editar_con_una_foto_invalida_muestra_el_aviso(entrar, ana, monkeypatch):
    ficha = hacer_ficha(responsable=ana, nombre="Viejo")
    monkeypatch.setattr(servicios, "agregar_fotografias", fallar_con(ImagenInvalida("Foto rota")))
    datos = {
        "especie": "perro",
        "nombre": "Nuevo",
        "tamano": "mediano",
        "edad_estimada": "3",
        "color": "marrón",
        "raza": "mestizo",
    }

    respuesta = entrar(ana).post(reverse("fichas:editar", args=[ficha.pk]), datos)

    assert respuesta.status_code == 200
    assert "Foto rota" in respuesta.content.decode()
    ficha.refresh_from_db()
    assert ficha.nombre == "Viejo"  # todo o nada


# --- administración ---


def test_en_el_admin_el_estado_solo_se_edita_al_crear(ana):
    administrador = FichaAnimalAdmin(FichaAnimal, site)

    assert administrador.get_readonly_fields(None) == ()
    assert administrador.get_readonly_fields(None, hacer_ficha(responsable=ana)) == ("estado",)


# --- huecos de la auditoría (H3 y H8) ---


def test_editar_con_texto_ofensivo_no_cambia_nada(entrar, ana):
    ficha = hacer_ficha(responsable=ana, nombre="Viejo")
    datos = {
        "especie": "perro",
        "nombre": "mierda",
        "tamano": "mediano",
        "edad_estimada": "3",
        "color": "marrón",
        "raza": "mestizo",
    }

    respuesta = entrar(ana).post(reverse("fichas:editar", args=[ficha.pk]), datos)

    assert respuesta.status_code == 200
    assert "Texto ofensivo" in respuesta.content.decode()
    ficha.refresh_from_db()
    assert ficha.nombre == "Viejo"


def test_la_fusion_sigue_andando_sin_modelo_de_favoritos(ana):
    principal = hacer_ficha(responsable=ana)
    sobrante = hacer_ficha(responsable=ana)

    assert fusionar_fichas(principal, sobrante) == principal


def test_los_favoritos_de_la_sobrante_pasan_a_la_principal_sin_repetirse(ana, beto, monkeypatch):
    from apps.fichas import fusion
    from apps.notificaciones.models import Notificacion

    # Notificacion tiene "usuario" y "ficha", como Favorito: sirve para probar el movimiento.
    monkeypatch.setattr(fusion, "_modelo_de_favoritos", lambda: Notificacion)
    principal = hacer_ficha(responsable=ana)
    sobrante = hacer_ficha(responsable=ana)
    baker.make(Notificacion, usuario=ana, ficha=principal)
    baker.make(Notificacion, usuario=ana, ficha=sobrante)
    baker.make(Notificacion, usuario=beto, ficha=sobrante)

    fusion._mover_favoritos(principal, sobrante)

    assert Notificacion.objects.filter(ficha=sobrante).count() == 0
    assert sorted(
        Notificacion.objects.filter(ficha=principal).values_list("usuario_id", flat=True)
    ) == sorted([ana.pk, beto.pk])
