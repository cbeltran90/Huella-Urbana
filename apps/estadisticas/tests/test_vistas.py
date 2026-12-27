from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.estadisticas import grilla, servicios
from apps.estadisticas.forms import FichasForm, PeriodoForm

from .conftest import CENTRO, hacer_ficha, publicar

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
INICIO = "estadisticas:inicio"
FICHAS = "estadisticas:fichas"

pytestmark = pytest.mark.django_db


@pytest.fixture
def entrar(client):
    def _entrar(usuario):
        client.force_login(usuario, backend=BACKEND_MODELO)
        return client

    return _entrar


# El período


def test_sin_elegir_nada_son_los_ultimos_30_dias():
    hoy = timezone.localdate()
    form = PeriodoForm({})

    assert form.is_valid()
    assert form.rango() == servicios.Periodo(hoy - timedelta(days=29), hoy)


def test_un_rango_de_fechas():
    form = PeriodoForm({"periodo": "rango", "desde": "2026-01-05", "hasta": "2026-02-10"})

    assert form.is_valid()
    periodo = form.rango()
    assert (periodo.desde.isoformat(), periodo.hasta.isoformat()) == ("2026-01-05", "2026-02-10")


@pytest.mark.parametrize(
    "datos",
    [
        {"periodo": "rango", "desde": "2026-02-10", "hasta": "2026-01-05"},
        {"periodo": "rango", "desde": "2026-02-10"},
        {"periodo": "rango"},
        {"periodo": "rango", "desde": "ayer", "hasta": "2026-01-05"},
        {"periodo": "siempre"},
    ],
)
def test_un_rango_invalido_lo_dice(datos):
    form = PeriodoForm(datos)

    assert not form.is_valid()
    assert form.non_field_errors() == ["Rango de fechas inválido"]


@pytest.mark.parametrize("datos", [{"tipo": "otro"}, {"especie": "loro"}, {"celda": "9999-1"}])
def test_un_indicador_que_no_existe_no_es_valido(datos):
    assert not FichasForm(datos).is_valid()


# Quién entra


@pytest.mark.parametrize("nombre", [INICIO, FICHAS])
def test_sin_permiso_no_se_entra(client, entrar, ana, nombre):
    assert reverse("cuentas:login") in client.get(reverse(nombre)).url
    assert entrar(ana).get(reverse(nombre)).status_code == 403


@pytest.mark.parametrize("rol", ["moderador", "organizacion"])
def test_el_menu_enlaza_solo_para_quien_puede(request, entrar, ana, rol):
    enlace = f'href="{reverse(INICIO)}"'

    assert enlace not in entrar(ana).get(reverse("core:inicio")).content.decode()
    usuario = request.getfixturevalue(rol)
    assert enlace in entrar(usuario).get(reverse("core:inicio")).content.decode()


def test_el_menu_enlaza_para_zoonosis(entrar, ana):
    ana.es_zoonosis = True
    ana.save()

    pagina = entrar(ana).get(reverse("core:inicio")).content.decode()

    assert reverse(INICIO) in pagina


# Los indicadores


def test_muestra_los_indicadores_del_periodo(entrar, organizacion):
    publicar("extravio", especie="gato")
    publicar("hallazgo", hace=60)

    respuesta = entrar(organizacion).get(reverse(INICIO))

    assert respuesta.status_code == 200
    contexto = respuesta.context
    assert contexto["total"] == 1
    extravio = next(f for f in contexto["tipos"] if f["clave"] == "extravio")
    assert (extravio["total"], extravio["ancho"]) == (1, 100)
    assert "?periodo=30&amp;tipo=extravio" in respuesta.content.decode()


def test_los_enlaces_conservan_el_rango_elegido(entrar, organizacion):
    publicar()
    hoy = timezone.localdate().isoformat()

    html = (
        entrar(organizacion)
        .get(reverse(INICIO), {"periodo": "rango", "desde": hoy, "hasta": hoy})
        .content.decode()
    )

    assert f"?periodo=rango&amp;desde={hoy}&amp;hasta={hoy}&amp;tipo=extravio" in html


def test_con_un_rango_invalido_no_muestra_indicadores(entrar, organizacion):
    html = entrar(organizacion).get(reverse(INICIO), {"periodo": "rango"}).content.decode()

    assert "Rango de fechas inválido" in html
    assert "Publicaciones por tipo" not in html


def test_sin_publicaciones_lo_avisa(entrar, organizacion):
    html = entrar(organizacion).get(reverse(INICIO)).content.decode()

    assert "No hubo publicaciones en este período." in html


def test_cada_celda_lleva_su_nivel_y_su_enlace(entrar, organizacion):
    for _ in range(4):
        publicar(punto=CENTRO)
    publicar(punto=(-68.2, -54.83))

    celdas = entrar(organizacion).get(reverse(INICIO)).context["celdas"]

    assert [(c["total"], c["nivel"]) for c in celdas] == [(4, 4), (1, 1)]
    assert celdas[0]["url"].endswith(f"celda={grilla.codigo_de(*CENTRO)}")


@pytest.mark.parametrize(
    ("maximo", "esperado"),
    [
        (1, [(4, 1, 1)]),
        (3, [(2, 1, 1), (3, 2, 2), (4, 3, 3)]),
        (10, [(1, 1, 2), (2, 3, 5), (3, 6, 7), (4, 8, 10)]),
    ],
)
def test_la_referencia_cubre_todas_las_cantidades(maximo, esperado):
    niveles = grilla.niveles(maximo)

    assert [(n["nivel"], n["desde"], n["hasta"]) for n in niveles] == esperado
    for n in niveles:
        for total in range(n["desde"], n["hasta"] + 1):
            assert grilla.nivel(total, maximo) == n["nivel"]


# Las fichas


def test_lista_las_fichas_del_indicador(entrar, organizacion):
    lola = hacer_ficha(nombre="Lola")
    publicar("extravio", ficha=lola, telefono_visible="2901 555555")
    publicar("hallazgo", ficha=hacer_ficha(nombre="Rocco"))
    publicar("extravio", ficha=hacer_ficha(nombre="Secreta", es_privada=True))

    html = entrar(organizacion).get(reverse(FICHAS), {"tipo": "extravio"}).content.decode()

    assert "Extravío" in html
    assert "Lola" in html
    assert reverse("fichas:detalle", args=[lola.pk]) in html
    assert "Rocco" not in html
    assert "Secreta" not in html
    assert "1 ficha privada" in html
    assert "2901 555555" not in html


def test_un_indicador_sin_fichas_lo_avisa(entrar, organizacion):
    html = entrar(organizacion).get(reverse(FICHAS), {"tipo": "silvestre"}).content.decode()

    assert "No hay fichas para mostrar." in html


def test_un_indicador_invalido_no_lista_nada(entrar, organizacion):
    publicar(ficha=hacer_ficha(nombre="Lola"))

    respuesta = entrar(organizacion).get(reverse(FICHAS), {"tipo": "otro"})

    assert respuesta.status_code == 404


def test_consultar_no_modifica_y_solo_acepta_get(entrar, organizacion):
    cliente = entrar(organizacion)

    assert cliente.post(reverse(INICIO)).status_code == 405
    assert cliente.post(reverse(FICHAS)).status_code == 405
