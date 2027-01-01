from datetime import timedelta

import pytest
from django.contrib.admin.models import LogEntry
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
