import pytest

from apps.cuentas.models import EstadoCuenta, Usuario
from apps.notificaciones import preferencias
from apps.notificaciones.eliminacion import borrar_notificaciones
from apps.notificaciones.models import Notificacion, PreferenciaNotificacion, SuscripcionPush

CLAVE = "clave-de-prueba-1"
Tipo = Notificacion.Tipo

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )


def estado(usuario):
    return {p.tipo: p.activa for p in preferencias.preferencias_de(usuario)}


def test_sin_preferencias_guardadas_todo_esta_activo():
    assert all(estado(crear_usuario("ana")).values())


def test_lista_todos_los_tipos_con_su_etiqueta():
    tipos = {p.tipo: p.etiqueta for p in preferencias.preferencias_de(crear_usuario("ana"))}

    assert tipos == dict(Tipo.choices)


def test_marca_como_obligatorias_las_alertas_y_los_avisos_del_sistema():
    obligatorias = {
        p.tipo for p in preferencias.preferencias_de(crear_usuario("ana")) if p.obligatoria
    }

    assert obligatorias == {Tipo.ALERTA_SANITARIA, Tipo.SISTEMA}


def test_guardar_desactiva_los_tipos_que_no_vienen():
    ana = crear_usuario("ana")

    preferencias.guardar_preferencias(ana, {Tipo.FAVORITO})

    actual = estado(ana)
    assert actual[Tipo.FAVORITO] is True
    assert actual[Tipo.NOVEDAD] is False
    assert actual[Tipo.POSTULACION_RECIBIDA] is False


def test_las_obligatorias_siguen_activas_aunque_no_vengan():
    ana = crear_usuario("ana")

    preferencias.guardar_preferencias(ana, set())

    actual = estado(ana)
    assert actual[Tipo.ALERTA_SANITARIA] is True
    assert actual[Tipo.SISTEMA] is True
    assert not PreferenciaNotificacion.objects.filter(
        tipo__in=[Tipo.ALERTA_SANITARIA, Tipo.SISTEMA]
    ).exists()


def test_volver_a_guardar_reemplaza_lo_anterior():
    ana = crear_usuario("ana")
    preferencias.guardar_preferencias(ana, set())

    preferencias.guardar_preferencias(ana, {Tipo.NOVEDAD})

    assert estado(ana)[Tipo.NOVEDAD] is True
    assert PreferenciaNotificacion.objects.filter(usuario=ana, tipo=Tipo.NOVEDAD).count() == 1


def test_un_tipo_inexistente_se_rechaza_sin_guardar_nada():
    ana = crear_usuario("ana")

    with pytest.raises(preferencias.PreferenciaNoPermitida):
        preferencias.guardar_preferencias(ana, {Tipo.FAVORITO, "chismes"})
    assert not PreferenciaNotificacion.objects.exists()


def test_las_preferencias_de_otro_usuario_no_cuentan():
    ana, beto = crear_usuario("ana"), crear_usuario("beto")
    preferencias.guardar_preferencias(beto, set())

    assert all(estado(ana).values())


def test_recibe_push_respeta_lo_que_desactivo():
    ana = crear_usuario("ana")
    preferencias.guardar_preferencias(ana, {Tipo.FAVORITO})

    assert preferencias.recibe_push(ana, Tipo.FAVORITO) is True
    assert preferencias.recibe_push(ana, Tipo.NOVEDAD) is False


def test_recibe_push_sin_preferencias_es_true():
    assert preferencias.recibe_push(crear_usuario("ana"), Tipo.NOVEDAD) is True


def test_recibe_push_de_obligatorias_siempre_es_true():
    ana = crear_usuario("ana")
    preferencias.guardar_preferencias(ana, set())

    assert preferencias.recibe_push(ana, Tipo.ALERTA_SANITARIA) is True
    assert preferencias.recibe_push(ana, Tipo.SISTEMA) is True


def test_al_eliminar_la_cuenta_se_borran_preferencias_y_suscripciones():
    ana, beto = crear_usuario("ana"), crear_usuario("beto")
    for usuario in (ana, beto):
        preferencias.guardar_preferencias(usuario, set())
        SuscripcionPush.objects.create(
            usuario=usuario,
            endpoint=f"https://push.example.com/{usuario.pk}",
            clave_p256dh="p256",
            clave_auth="auth",
        )

    borrar_notificaciones(ana)

    assert not PreferenciaNotificacion.objects.filter(usuario=ana).exists()
    assert not SuscripcionPush.objects.filter(usuario=ana).exists()
    assert PreferenciaNotificacion.objects.filter(usuario=beto).exists()
    assert SuscripcionPush.objects.filter(usuario=beto).exists()
