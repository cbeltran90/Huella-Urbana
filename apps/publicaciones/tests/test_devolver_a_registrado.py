from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker

from apps.cuentas.models import EstadoCuenta, Rol
from apps.fichas import devolucion
from apps.fichas.models import FichaAnimal
from apps.notificaciones.models import Notificacion
from apps.publicaciones.models import Publicacion
from apps.transito.models import Alojamiento, MovimientoPuntos, PerfilTransito, Postulacion

from .conftest import hacer_publicacion

pytestmark = pytest.mark.django_db

Estado = FichaAnimal.Estado


def crear_usuario(django_user_model, correo, rol=Rol.REGISTRADO):
    return django_user_model.objects.create_user(
        correo,
        correo.split("@")[0],
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        rol=rol,
    )


@pytest.fixture
def moderador(django_user_model):
    return crear_usuario(django_user_model, "mod@ejemplo.com", Rol.MODERADOR)


@pytest.fixture
def duena(django_user_model):
    return crear_usuario(django_user_model, "duena@ejemplo.com")


@pytest.fixture
def en_adopcion(ana):
    ficha = baker.make(
        FichaAnimal,
        especie="perro",
        nombre="Rex",
        estado=Estado.EN_ADOPCION,
        cuidador=ana,
        es_privada=False,
    )
    hacer_publicacion(ana, tipo=Publicacion.Tipo.ADOPCION, ficha=ficha)
    return ficha


def postular(ficha, usuario, estado=Postulacion.Estado.PENDIENTE):
    return Postulacion.objects.create(
        ficha=ficha,
        usuario=usuario,
        tipo=Postulacion.Tipo.ADOPCION,
        contacto="contacto",
        estado=estado,
    )


def en_un_hogar(ficha, usuario_del_hogar):
    """La ficha, en tránsito, alojada hace 60 días: de sobra para sumar puntos si correspondiera."""
    ficha.estado = Estado.EN_TRANSITO
    ficha.cuidador = None
    ficha.save(update_fields=["estado", "cuidador"])
    hogar = PerfilTransito.objects.create(
        usuario=usuario_del_hogar,
        especies_aceptadas="perro",
        tamano_maximo="mediano",
        duracion_maxima_dias=90,
        cupo_declarado=2,
    )
    hoy = timezone.localdate()
    return Alojamiento.objects.create(
        ficha=ficha,
        hogar=hogar,
        fecha_ingreso=hoy - timedelta(days=60),
        fecha_fin_prevista=hoy + timedelta(days=30),
    )


def test_devuelve_a_la_cuenta_del_responsable(en_adopcion, moderador, duena):
    devolucion.devolver_a_registrado(en_adopcion, moderador, responsable=duena)

    en_adopcion.refresh_from_db()
    assert en_adopcion.estado == Estado.REGISTRADO
    assert en_adopcion.responsable == duena
    assert en_adopcion.cuidador is None
    assert en_adopcion.contacto_externo == ""
    assert en_adopcion.publicaciones.get().estado == Publicacion.Estado.RESUELTA
    assert Notificacion.objects.filter(usuario=duena, ficha=en_adopcion).exists()


def test_si_no_es_usuario_se_carga_su_contacto(en_adopcion, moderador):
    devolucion.devolver_a_registrado(en_adopcion, moderador, contacto="  2901 555 0000 ")

    en_adopcion.refresh_from_db()
    assert en_adopcion.responsable is None
    assert en_adopcion.contacto_externo == "2901 555 0000"


def test_descarta_las_postulaciones_y_avisa(en_adopcion, moderador, duena, beto):
    pendiente = postular(en_adopcion, beto)

    devolucion.devolver_a_registrado(en_adopcion, moderador, responsable=duena)

    pendiente.refresh_from_db()
    assert pendiente.estado == Postulacion.Estado.DESCARTADA
    assert Notificacion.objects.filter(
        usuario=beto, tipo=Notificacion.Tipo.RESULTADO_POSTULACION
    ).exists()


def test_si_estaba_en_un_hogar_cierra_la_estadia_sin_puntos(
    en_adopcion, moderador, duena, django_user_model
):
    usuario_del_hogar = crear_usuario(django_user_model, "hogar@ejemplo.com")
    estadia = en_un_hogar(en_adopcion, usuario_del_hogar)

    devolucion.devolver_a_registrado(en_adopcion, moderador, responsable=duena)

    estadia.refresh_from_db()
    assert estadia.motivo_fin == Alojamiento.MotivoFin.DEVUELTO
    assert estadia.fecha_fin_real is not None
    assert not MovimientoPuntos.objects.exists()
    assert Notificacion.objects.filter(usuario=usuario_del_hogar, ficha=en_adopcion).exists()
    en_adopcion.refresh_from_db()
    assert en_adopcion.estado == Estado.REGISTRADO


def test_solo_un_moderador(en_adopcion, ana, duena):
    with pytest.raises(devolucion.DevolucionNoPermitida):
        devolucion.devolver_a_registrado(en_adopcion, ana, responsable=duena)

    en_adopcion.refresh_from_db()
    assert en_adopcion.estado == Estado.EN_ADOPCION


def test_solo_si_esta_en_adopcion_o_transito(en_adopcion, moderador, duena):
    en_adopcion.estado = Estado.REGISTRADO
    en_adopcion.save(update_fields=["estado"])

    with pytest.raises(devolucion.DevolucionNoPermitida):
        devolucion.devolver_a_registrado(en_adopcion, moderador, responsable=duena)


def test_sin_responsable_ni_contacto_no_cambia_nada(en_adopcion, moderador):
    with pytest.raises(devolucion.DevolucionNoPermitida, match="Indicá"):
        devolucion.devolver_a_registrado(en_adopcion, moderador)

    en_adopcion.refresh_from_db()
    assert en_adopcion.estado == Estado.EN_ADOPCION
    assert en_adopcion.publicaciones.get().estado == Publicacion.Estado.VIGENTE


def test_la_vista_devuelve_con_el_correo(entrar, en_adopcion, moderador, duena):
    url = reverse("fichas:devolver", args=[en_adopcion.pk])

    assert entrar(moderador).get(url).status_code == 200
    respuesta = entrar(moderador).post(url, {"email": "DUENA@ejemplo.com"})

    assert respuesta.status_code == 302
    en_adopcion.refresh_from_db()
    assert en_adopcion.estado == Estado.REGISTRADO
    assert en_adopcion.responsable == duena


def test_la_vista_avisa_si_no_hay_cuenta(entrar, en_adopcion, moderador):
    url = reverse("fichas:devolver", args=[en_adopcion.pk])

    respuesta = entrar(moderador).post(url, {"email": "nadie@ejemplo.com"})

    assert respuesta.status_code == 200
    assert "No hay ninguna cuenta" in respuesta.content.decode()
    en_adopcion.refresh_from_db()
    assert en_adopcion.estado == Estado.EN_ADOPCION


def test_la_vista_rechaza_a_quien_no_es_moderador(entrar, en_adopcion, beto):
    url = reverse("fichas:devolver", args=[en_adopcion.pk])

    assert entrar(beto).post(url, {"contacto": "x"}).status_code == 403


def test_el_boton_es_solo_para_moderadores(entrar, en_adopcion, moderador, beto):
    url = reverse("fichas:detalle", args=[en_adopcion.pk])

    assert "Devolver a registrado" in entrar(moderador).get(url).content.decode()
    assert "Devolver a registrado" not in entrar(beto).get(url).content.decode()
