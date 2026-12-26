from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.contenidos import novedades
from apps.contenidos.forms import AlertaForm, NovedadForm
from apps.contenidos.models import ContenidoInformativo
from apps.notificaciones.models import Notificacion

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
LISTA = "contenidos:novedades"
EMITIR = "contenidos:emitir_alerta"
INICIO = "core:inicio"

pytestmark = pytest.mark.django_db


def dia(dias):
    return timezone.localdate() + timedelta(days=dias)


def datos(**cambios):
    return {
        "titulo": "Caso de rabia",
        "descripcion": "Evitá el contacto con murciélagos.",
        "organismo_emisor": "Zoonosis",
        "url_fuente": "https://ejemplo.com/rabia",
        "vigencia_hasta": dia(7),
        **cambios,
    }


def crear(**cambios):
    return ContenidoInformativo.objects.create(
        **{"tipo": "alerta", "categoria": "salud", **datos(**cambios)}
    )


def url(contenido):
    return reverse("contenidos:novedad", args=[contenido.pk])


@pytest.fixture
def entrar(client):
    def _entrar(usuario):
        client.force_login(usuario, backend=BACKEND_MODELO)
        return client

    return _entrar


# Emitir


def test_emitir_la_publica_y_avisa_a_todos(entrar, refugio, ana):
    cliente = entrar(refugio)
    assert reverse(EMITIR) in cliente.get(reverse(LISTA)).content.decode()

    respuesta = cliente.post(reverse(EMITIR), datos(), follow=True)

    alerta = ContenidoInformativo.objects.get()
    assert (alerta.tipo, alerta.autor, alerta.vigencia_hasta) == ("alerta", refugio, dia(7))
    assert respuesta.redirect_chain[0][0] == f"{url(alerta)}?publicada=1"
    avisos = Notificacion.objects.filter(tipo=Notificacion.Tipo.ALERTA_SANITARIA)
    assert {aviso.usuario for aviso in avisos} == {refugio, ana}
    aviso = avisos[0]
    assert aviso.titulo == "Caso de rabia"
    assert aviso.mensaje == f"Alerta de Zoonosis, vigente hasta el {dia(7):%d/%m/%Y}"
    assert aviso.contenido == alerta


@pytest.mark.parametrize(
    ("campo", "mensaje"),
    [
        ("titulo", "Ingresá el título"),
        ("descripcion", "Ingresá la descripción"),
        ("organismo_emisor", "Ingresá el organismo emisor"),
        ("url_fuente", "Ingresá el enlace a la fuente"),
        ("vigencia_hasta", "Ingresá hasta cuándo está vigente"),
    ],
)
def test_si_faltan_datos_lo_dice_y_no_la_publica(entrar, refugio, campo, mensaje):
    html = entrar(refugio).post(reverse(EMITIR), datos(**{campo: ""})).content.decode()

    assert mensaje in html
    assert not ContenidoInformativo.objects.exists()
    assert not Notificacion.objects.exists()


def test_la_vigencia_puede_ser_hoy_pero_no_una_fecha_pasada():
    assert AlertaForm(datos(vigencia_hasta=dia(0))).is_valid()
    form = AlertaForm(datos(vigencia_hasta=dia(-1)))
    assert form.errors["vigencia_hasta"] == ["La vigencia no puede ser una fecha pasada"]


def test_rechaza_el_texto_ofensivo():
    assert AlertaForm(datos(titulo="Una mierda")).errors["titulo"] == ["Texto ofensivo"]


def test_no_se_emite_desde_el_formulario_de_novedades():
    form = NovedadForm({**datos(), "tipo": "alerta", "categoria": "salud"})

    assert "tipo" in form.errors


def test_sin_permiso_no_se_emite(client, entrar, ana):
    assert reverse("cuentas:login") in client.get(reverse(EMITIR)).url
    assert entrar(ana).get(reverse(EMITIR)).status_code == 403
    assert entrar(ana).post(reverse(EMITIR), datos()).status_code == 403
    assert not ContenidoInformativo.objects.exists()


# Fijada en el encabezado


def test_la_alerta_vigente_esta_fijada_en_todas_las_paginas(client, entrar, ana):
    alerta = crear()

    for direccion in (reverse(INICIO), reverse("mapa:mapa"), reverse("cuentas:login")):
        html = client.get(direccion).content.decode()
        assert "Caso de rabia" in html
        assert url(alerta) in html
        assert html.index("Caso de rabia") < html.index("<main")
    assert "Caso de rabia" in entrar(ana).get(reverse(INICIO)).content.decode()


def test_se_muestra_hasta_el_ultimo_dia_inclusive(client):
    crear(titulo="Vence hoy", vigencia_hasta=dia(0))
    vencida = crear(titulo="Venció ayer", vigencia_hasta=dia(-1))

    html = client.get(reverse(INICIO)).content.decode()

    assert "Vence hoy" in html
    assert "Venció ayer" not in html
    assert "Esta alerta ya no está vigente." in client.get(url(vencida)).content.decode()


def test_sin_alertas_no_se_muestra_nada(client):
    assert "Alerta sanitaria" not in client.get(reverse(INICIO)).content.decode()


def test_el_listado_de_novedades_no_incluye_las_alertas(client):
    crear()

    assert len(client.get(reverse(LISTA)).context["pagina"]) == 0
    assert list(novedades.alertas_vigentes()) == [ContenidoInformativo.objects.get()]


def test_la_alerta_muestra_su_vigencia_y_la_fuente(client):
    html = client.get(url(crear())).content.decode()

    assert f"{dia(7):%d/%m/%Y}" in html
    assert 'href="https://ejemplo.com/rabia"' in html
    assert "Esta alerta ya no está vigente." not in html
