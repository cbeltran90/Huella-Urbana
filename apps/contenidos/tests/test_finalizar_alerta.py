from datetime import timedelta

import pytest
from django.contrib.admin.models import LogEntry
from django.urls import reverse
from django.utils import timezone

from apps.contenidos import novedades
from apps.contenidos.models import ContenidoInformativo

pytestmark = pytest.mark.django_db


def dia(dias):
    return timezone.localdate() + timedelta(days=dias)


def alerta(autor=None, **cambios):
    """Una alerta vigente por una semana; 'cambios' reemplaza cualquier dato."""
    datos = {
        "tipo": ContenidoInformativo.Tipo.ALERTA,
        "categoria": ContenidoInformativo.Categoria.SALUD,
        "titulo": "Caso de rabia",
        "descripcion": "Evitá el contacto con murciélagos.",
        "organismo_emisor": "Zoonosis",
        "url_fuente": "https://ejemplo.com/rabia",
        "vigencia_hasta": dia(7),
        "autor": autor,
        **cambios,
    }
    return ContenidoInformativo.objects.create(**datos)


@pytest.mark.parametrize("quien", ["moderador", "administrador"])
def test_moderadores_y_administradores_la_finalizan(request, quien, refugio):
    usuario = request.getfixturevalue(quien)
    vigente = alerta(autor=refugio)

    novedades.finalizar_alerta(usuario, vigente)

    vigente.refresh_from_db()
    assert vigente.vigencia_hasta == dia(-1)
    assert vigente.vencida
    assert list(novedades.alertas_vigentes()) == []


def test_la_organizacion_que_la_emitio_la_finaliza(refugio):
    propia = alerta(autor=refugio)

    novedades.finalizar_alerta(refugio, propia)

    propia.refresh_from_db()
    assert propia.vencida


def test_otra_organizacion_no_la_finaliza(refugio, zoonosis):
    ajena = alerta(autor=refugio)

    with pytest.raises(novedades.FinalizacionNoPermitida):
        novedades.finalizar_alerta(zoonosis, ajena)

    ajena.refresh_from_db()
    assert ajena.vigencia_hasta == dia(7)


def test_una_persona_comun_no_la_finaliza(ana, refugio):
    vigente = alerta(autor=refugio)

    assert not novedades.puede_finalizar(ana, vigente)
    with pytest.raises(novedades.FinalizacionNoPermitida):
        novedades.finalizar_alerta(ana, vigente)


def test_una_alerta_vencida_no_se_finaliza(moderador):
    assert not novedades.puede_finalizar(moderador, alerta(vigencia_hasta=dia(-1)))


def test_una_alerta_vigente_hasta_hoy_se_puede_finalizar(moderador):
    de_hoy = alerta(vigencia_hasta=dia(0))

    novedades.finalizar_alerta(moderador, de_hoy)

    de_hoy.refresh_from_db()
    assert de_hoy.vigencia_hasta == dia(-1)


def test_una_novedad_no_es_una_alerta(moderador):
    novedad = ContenidoInformativo.objects.create(
        tipo=ContenidoInformativo.Tipo.NOVEDAD,
        categoria=ContenidoInformativo.Categoria.SALUD,
        titulo="Vacunación",
        descripcion="Sin turno.",
        organismo_emisor="Zoonosis",
        url_fuente="https://ejemplo.com/vacunas",
    )

    assert not novedades.puede_finalizar(moderador, novedad)


def test_queda_en_el_registro_de_acciones(moderador):
    vigente = alerta()

    novedades.finalizar_alerta(moderador, vigente)

    registro = LogEntry.objects.get(object_id=str(vigente.pk))
    assert registro.user == moderador
    assert registro.change_message == "Alerta sanitaria finalizada antes de su vigencia."


# La pantalla

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
BOTON = "Finalizar alerta</a>"


def detalle(contenido):
    return reverse("contenidos:novedad", args=[contenido.pk])


def finalizar(contenido):
    return reverse("contenidos:finalizar_alerta", args=[contenido.pk])


@pytest.fixture
def entrar(client):
    def _entrar(usuario):
        client.force_login(usuario, backend=BACKEND_MODELO)
        return client

    return _entrar


def test_quien_puede_ve_el_boton_y_los_demas_no(client, entrar, moderador, ana, refugio):
    vigente = alerta(autor=refugio)

    assert BOTON not in client.get(detalle(vigente)).content.decode()
    assert BOTON not in entrar(ana).get(detalle(vigente)).content.decode()
    assert BOTON in entrar(moderador).get(detalle(vigente)).content.decode()


def test_la_confirmacion_no_cambia_nada(entrar, refugio):
    propia = alerta(autor=refugio)

    respuesta = entrar(refugio).get(finalizar(propia))

    assert respuesta.status_code == 200
    assert "Sí, finalizar" in respuesta.content.decode()
    propia.refresh_from_db()
    assert propia.vigencia_hasta == dia(7)


def test_al_confirmar_deja_de_mostrarse_en_el_encabezado(entrar, refugio):
    propia = alerta(autor=refugio)
    cliente = entrar(refugio)

    respuesta = cliente.post(finalizar(propia))

    assert respuesta.status_code == 302
    assert respuesta.url == f"{detalle(propia)}?finalizada=1"
    html = cliente.get(respuesta.url).content.decode()
    assert "Listo, la alerta ya no se muestra en el encabezado." in html
    assert "Esta alerta ya no está vigente." in html
    assert "Alerta sanitaria:" not in html


def test_sin_permiso_no_se_finaliza(entrar, ana, refugio):
    vigente = alerta(autor=refugio)

    assert entrar(ana).post(finalizar(vigente)).status_code == 403
    vigente.refresh_from_db()
    assert vigente.vigencia_hasta == dia(7)


def test_sin_sesion_va_al_ingreso(client, refugio):
    respuesta = client.get(finalizar(alerta(autor=refugio)))

    assert respuesta.status_code == 302
    assert respuesta.url.startswith("/cuentas/ingresar/")


def test_una_vencida_no_se_puede_finalizar(entrar, moderador):
    vencida = alerta(vigencia_hasta=dia(-1))

    assert BOTON not in entrar(moderador).get(detalle(vencida)).content.decode()
    assert entrar(moderador).post(finalizar(vencida)).status_code == 403
