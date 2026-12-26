import pytest
from django.urls import reverse

from apps.contenidos.forms import ContactoForm
from apps.contenidos.models import ContactoUtil

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
DIRECTORIO = "contenidos:contactos"
NUEVO = "contenidos:nuevo_contacto"
DATOS = {
    "nombre": "Clínica Sur",
    "tipo": "veterinaria",
    "url": "",
    "telefono": "2901 421234",
    "whatsapp": "",
}

pytestmark = pytest.mark.django_db


def url(accion, contacto):
    return reverse(f"contenidos:{accion}", args=[contacto.pk])


@pytest.fixture
def entrar(client):
    def _entrar(usuario):
        client.force_login(usuario, backend=BACKEND_MODELO)
        return client

    return _entrar


@pytest.fixture
def contacto():
    return ContactoUtil.objects.create(
        nombre="Clínica Sur", tipo="veterinaria", telefono="2901 421234"
    )


# Los datos


@pytest.mark.parametrize(
    "medio", [{"url": "https://ejemplo.com"}, {"telefono": "103"}, {"whatsapp": "2901 555555"}]
)
def test_alcanza_con_un_medio_de_contacto(medio):
    assert ContactoForm({**DATOS, "telefono": "", **medio}).is_valid()


def test_datos_incompletos_dice_todo_lo_que_falta():
    form = ContactoForm({})

    assert not form.is_valid()
    assert form.errors["nombre"] == ["Ingresá el nombre"]
    assert form.errors["tipo"] == ["Elegí el tipo"]
    assert form.non_field_errors() == ["Cargá al menos un sitio web, un teléfono o un WhatsApp"]


@pytest.mark.parametrize(
    ("campo", "valor", "mensaje"),
    [
        ("url", "javascript:alert(1)", "Ingresá una dirección web válida"),
        ("telefono", "no tiene", "Ingresá un teléfono válido"),
        ("whatsapp", "421", "Ingresá un WhatsApp válido, con característica"),
        ("nombre", "Pelotudo SA", "Texto ofensivo"),
        ("tipo", "peluquería", "Elegí el tipo"),
    ],
)
def test_rechaza_los_datos_invalidos(campo, valor, mensaje):
    form = ContactoForm({**DATOS, campo: valor})

    assert not form.is_valid()
    assert form.errors[campo] == [mensaje]


def test_un_medio_invalido_no_pide_ademas_que_cargues_uno():
    form = ContactoForm({**DATOS, "telefono": "no tiene"})

    assert not form.is_valid()
    assert not form.non_field_errors()


def test_una_direccion_sin_protocolo_queda_con_https():
    form = ContactoForm({**DATOS, "url": "ejemplo.com"})

    assert form.is_valid()
    assert form.cleaned_data["url"] == "https://ejemplo.com"


# Agregar, modificar y eliminar


@pytest.mark.parametrize("rol", ["moderador", "administrador"])
def test_agrega_un_contacto(request, entrar, rol):
    cliente = entrar(request.getfixturevalue(rol))
    assert reverse(NUEVO) in cliente.get(reverse(DIRECTORIO)).content.decode()

    respuesta = cliente.post(reverse(NUEVO), DATOS, follow=True)

    contacto = ContactoUtil.objects.get()
    assert (contacto.nombre, contacto.telefono) == ("Clínica Sur", "2901 421234")
    html = respuesta.content.decode()
    assert "Guardaste el contacto." in html
    assert "Clínica Sur" in html


def test_con_datos_incompletos_muestra_los_errores_y_no_guarda(entrar, moderador):
    html = entrar(moderador).post(reverse(NUEVO), {"nombre": "Sin nada"}).content.decode()

    assert "Elegí el tipo" in html
    assert "Cargá al menos un sitio web" in html
    assert not ContactoUtil.objects.exists()


def test_modifica_un_contacto(entrar, moderador, contacto):
    cliente = entrar(moderador)
    assert 'value="2901 421234"' in cliente.get(url("editar_contacto", contacto)).content.decode()

    cliente.post(url("editar_contacto", contacto), {**DATOS, "nombre": "Clínica Norte"})

    contacto.refresh_from_db()
    assert contacto.nombre == "Clínica Norte"
    assert ContactoUtil.objects.count() == 1


def test_elimina_un_contacto_despues_de_confirmar(entrar, moderador, contacto):
    cliente = entrar(moderador)
    html = cliente.get(url("eliminar_contacto", contacto)).content.decode()
    assert "¿Eliminar a Clínica Sur?" in html
    assert ContactoUtil.objects.exists()

    respuesta = cliente.post(url("eliminar_contacto", contacto), follow=True)

    assert not ContactoUtil.objects.exists()
    assert "Eliminaste el contacto." in respuesta.content.decode()


# Quién puede


def test_la_entrada_ofrece_editar_y_eliminar_solo_a_quien_puede(
    entrar, client, ana, moderador, contacto
):
    enlaces = [url("editar_contacto", contacto), url("eliminar_contacto", contacto)]
    entrada = url("contacto", contacto)

    html = entrar(ana).get(entrada).content.decode()
    assert not any(enlace in html for enlace in enlaces)
    html = entrar(moderador).get(entrada).content.decode()
    assert all(enlace in html for enlace in enlaces)


@pytest.mark.parametrize("rol", ["ana", "refugio", "zoonosis"])
def test_los_demas_no_administran(request, entrar, contacto, rol):
    cliente = entrar(request.getfixturevalue(rol))

    assert reverse(NUEVO) not in cliente.get(reverse(DIRECTORIO)).content.decode()
    for direccion in (
        reverse(NUEVO),
        url("editar_contacto", contacto),
        url("eliminar_contacto", contacto),
    ):
        assert cliente.get(direccion).status_code == 403
        assert cliente.post(direccion, DATOS).status_code == 403
    assert ContactoUtil.objects.count() == 1


def test_un_visitante_va_al_ingreso(client, contacto):
    for direccion in (reverse(NUEVO), url("eliminar_contacto", contacto)):
        assert reverse("cuentas:login") in client.post(direccion).url
    assert ContactoUtil.objects.exists()
