import pytest
from django.urls import reverse

from apps.adopcion import devolucion
from apps.adopcion.forms import DevolucionForm
from apps.adopcion.models import Adopcion, Devolucion
from apps.cuentas.models import Domicilio, Rol
from apps.fichas.models import FichaAnimal

from .conftest import BACKEND_MODELO, PUNTO, hacer_ficha

Estado = FichaAnimal.Estado
OTRA = {"destino": "otra", "quien": "Marta", "telefono": "2901 555555"}

pytestmark = pytest.mark.django_db


def url(ficha):
    return reverse("adopcion:devolver", args=[ficha.pk])


def detalle(ficha):
    return reverse("fichas:detalle", args=[ficha.pk])


def con_domicilio(usuario):
    Domicilio.objects.create(usuario=usuario, ubicacion=PUNTO, ubicacion_desplazada=PUNTO)
    return usuario


def adoptada(adoptante, entrego=None, **campos):
    ficha = hacer_ficha(Estado.REGISTRADO, responsable=adoptante, nombre="Lola", **campos)
    Adopcion.objects.create(ficha=ficha, adoptante=adoptante, entregado_por=entrego)
    return ficha


@pytest.fixture
def entrar(client):
    def _entrar(usuario):
        client.force_login(usuario, backend=BACKEND_MODELO)
        return client

    return _entrar


# El botón


def test_el_adoptante_ve_el_boton_en_la_ficha(entrar, ana, beto):
    ficha = adoptada(ana, beto)

    assert url(ficha) in entrar(ana).get(detalle(ficha)).content.decode()


def test_los_demas_no_ven_el_boton(client, entrar, ana, beto):
    ficha = adoptada(ana, beto)

    assert url(ficha) not in client.get(detalle(ficha)).content.decode()
    assert url(ficha) not in entrar(beto).get(detalle(ficha)).content.decode()


# El formulario


def test_pregunta_con_quien_queda(entrar, ana, beto):
    con_domicilio(ana)
    ficha = adoptada(ana, beto)

    html = entrar(ana).get(url(ficha)).content.decode()

    assert "Vuelve con Beto" in html
    assert 'name="motivo"' in html
    assert "mapa-ubicacion" not in html
    ficha.refresh_from_db()
    assert ficha.estado == Estado.REGISTRADO


def test_si_no_puede_volver_pide_directamente_quien_la_tiene(entrar, ana):
    con_domicilio(ana)
    ficha = adoptada(ana)

    html = entrar(ana).get(url(ficha)).content.decode()

    assert 'name="destino"' not in html
    assert 'name="quien"' in html
    assert 'name="telefono"' in html


def test_sin_domicilio_del_adoptante_muestra_el_mapa(entrar, ana):
    ficha = adoptada(ana)

    assert "mapa-ubicacion" in entrar(ana).get(url(ficha)).content.decode()


def test_vuelve_con_quien_la_entrego(entrar, ana, beto):
    con_domicilio(beto)
    ficha = adoptada(ana, beto)

    respuesta = entrar(ana).post(url(ficha), {"motivo": "Me mudo", "destino": "entrego"})

    assert respuesta.url == f"{detalle(ficha)}?devuelta=1"
    ficha.refresh_from_db()
    assert (ficha.estado, ficha.cuidador) == (Estado.EN_ADOPCION, beto)
    assert "Lola vuelve a buscar familia" in entrar(ana).get(respuesta.url).content.decode()


def test_queda_con_otra_persona(entrar, ana, beto):
    con_domicilio(ana)
    ficha = adoptada(ana, beto)

    entrar(ana).post(url(ficha), {"motivo": "Me mudo", **OTRA})

    ficha.refresh_from_db()
    assert ficha.cuidador is None
    assert ficha.cuidador_contacto == "Marta, 2901 555555"


def test_si_vuelve_con_quien_la_entrego_ignora_los_datos_de_otra_persona(entrar, ana, beto):
    con_domicilio(beto)
    ficha = adoptada(ana, beto)

    entrar(ana).post(
        url(ficha), {**OTRA, "telefono": "no sé", "motivo": "Me mudo", "destino": "entrego"}
    )

    ficha.refresh_from_db()
    assert (ficha.cuidador, ficha.cuidador_contacto) == (beto, "")


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"motivo": "  "}, devolucion.MENSAJE_FALTA_MOTIVO),
        ({"motivo": "Es una mierda"}, "Texto ofensivo"),
        ({"quien": ""}, "Indicá quién tiene ahora a la mascota"),
        ({"quien": "Un pelotudo"}, "Texto ofensivo"),
        ({"telefono": ""}, "Indicá un teléfono de contacto"),
        ({"telefono": "no tiene"}, "Ingresá un teléfono válido"),
        ({"destino": ""}, "Elegí con quién queda"),
    ],
)
def test_si_falta_un_dato_o_es_invalido_no_se_devuelve(entrar, ana, beto, cambios, mensaje):
    con_domicilio(ana)
    ficha = adoptada(ana, beto)

    respuesta = entrar(ana).post(url(ficha), {"motivo": "Me mudo", **OTRA, **cambios})

    assert respuesta.status_code == 200
    assert mensaje in respuesta.content.decode()
    assert not Devolucion.objects.exists()


def test_sin_punto_en_el_mapa_lo_pide(entrar, ana):
    ficha = adoptada(ana)

    html = entrar(ana).post(url(ficha), {"motivo": "Me mudo", **OTRA}).content.decode()

    assert devolucion.MENSAJE_FALTA_PUNTO in html
    assert not Devolucion.objects.exists()


def test_con_el_punto_marcado_se_devuelve(entrar, ana):
    ficha = adoptada(ana)
    punto = {"latitud": "-54.8019", "longitud": "-68.3030"}

    entrar(ana).post(url(ficha), {"motivo": "Me mudo", **OTRA, **punto})

    ficha.refresh_from_db()
    assert ficha.estado == Estado.EN_ADOPCION


def test_el_contacto_mas_largo_entra_en_la_ficha():
    datos = {**OTRA, "motivo": "Me mudo", "quien": "a b" * 20, "telefono": "1" * 30}
    form = DevolucionForm(datos, receptor=None)

    assert form.is_valid(), form.errors
    assert len(form.contacto()) <= devolucion.CONTACTO_MAXIMO


# Quién puede entrar


def test_un_visitante_va_al_ingreso(client, ana, beto):
    respuesta = client.get(url(adoptada(ana, beto)))

    assert respuesta.status_code == 302
    assert reverse("cuentas:login") in respuesta.url


def test_otra_persona_no_puede(entrar, ana, beto):
    ficha = adoptada(ana, beto)

    assert entrar(beto).get(url(ficha)).status_code == 403
    assert entrar(beto).post(url(ficha), {"motivo": "Me mudo"}).status_code == 403


def test_una_ficha_privada_ajena_no_se_encuentra(entrar, ana, beto):
    ficha = adoptada(ana, beto, es_privada=True)

    assert entrar(beto).get(url(ficha)).status_code == 404


# Lo que se ve después en la ficha


def test_el_motivo_lo_ve_solo_quien_la_tiene_a_cargo(client, entrar, ana, beto, carla):
    con_domicilio(beto)
    ficha = adoptada(ana, beto)
    devolucion.registrar_devolucion(ficha, ana, "Le gruñe al gato")

    assert "Le gruñe al gato" not in client.get(detalle(ficha)).content.decode()
    assert "Le gruñe al gato" in entrar(beto).get(detalle(ficha)).content.decode()
    for otra in (ana, carla):
        assert "Le gruñe al gato" not in entrar(otra).get(detalle(ficha)).content.decode()


def test_si_quedo_con_alguien_sin_cuenta_el_moderador_ve_motivo_y_contacto(
    entrar, ana, beto, carla
):
    con_domicilio(ana)
    ficha = adoptada(ana, beto)
    devolucion.registrar_devolucion(ficha, ana, "Me mudo", contacto="Marta, 2901 555555")
    assert "2901 555555" not in entrar(carla).get(detalle(ficha)).content.decode()
    carla.rol = Rol.MODERADOR
    carla.save()

    html = entrar(carla).get(detalle(ficha)).content.decode()

    assert "Me mudo" in html
    assert "Marta, 2901 555555" in html
