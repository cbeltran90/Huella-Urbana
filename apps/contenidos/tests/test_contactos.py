import pytest
from django.urls import reverse

from apps.contenidos import caniles
from apps.contenidos.models import ContactoUtil

Tipo = ContactoUtil.Tipo
DIRECTORIO = "contenidos:contactos"

pytestmark = pytest.mark.django_db


def crear(nombre="Clínica Sur", tipo=Tipo.VETERINARIA, **campos):
    return ContactoUtil.objects.create(nombre=nombre, tipo=tipo, **campos)


def ver(client, contacto):
    return client.get(reverse("contenidos:contacto", args=[contacto.pk])).content.decode()


# Los medios de contacto


def test_los_medios_son_solo_los_cargados():
    completo = crear(
        url="https://ejemplo.com", telefono="(2901) 42-1234", whatsapp="2901 15 555555"
    )

    assert completo.medios() == [
        {"nombre": "Sitio web", "texto": "https://ejemplo.com", "enlace": "https://ejemplo.com"},
        {"nombre": "Teléfono", "texto": "(2901) 42-1234", "enlace": "tel:2901421234"},
        {
            "nombre": "WhatsApp",
            "texto": "2901 15 555555",
            "enlace": "https://wa.me/5492901555555",
        },
    ]
    assert [m["nombre"] for m in crear(telefono="103").medios()] == ["Teléfono"]


def test_el_telefono_conserva_el_prefijo_internacional():
    assert crear(telefono="+54 2901 421234").medios()[0]["enlace"] == "tel:+542901421234"


# El directorio


def test_cualquiera_ve_las_entradas_agrupadas_por_tipo(client):
    zeta = crear("Zeta")
    crear("Alfa")
    crear("Refugio Austral", Tipo.REFUGIO)

    respuesta = client.get(reverse(DIRECTORIO))

    assert respuesta.status_code == 200
    grupos = [
        (g["nombre"], [c.nombre for c in g["contactos"]]) for g in respuesta.context["grupos"]
    ]
    assert grupos == [("Veterinarias", ["Alfa", "Zeta"]), ("Refugios", ["Refugio Austral"])]
    assert reverse("contenidos:contacto", args=[zeta.pk]) in respuesta.content.decode()


def test_sin_entradas_lo_avisa(client):
    html = client.get(reverse(DIRECTORIO)).content.decode()

    assert "El directorio todavía no tiene contactos." in html


def test_el_menu_enlaza_al_directorio_sin_sesion(client):
    assert reverse(DIRECTORIO) in client.get(reverse("core:inicio")).content.decode()


# Una entrada


def test_la_entrada_muestra_sus_medios_con_enlace(client):
    html = ver(client, crear(url="https://ejemplo.com", whatsapp="2901 555555"))

    assert 'href="https://ejemplo.com"' in html
    assert 'href="https://wa.me/5492901555555"' in html
    assert "tel:" not in html


def test_una_entrada_que_no_existe_da_404(client):
    assert client.get(reverse("contenidos:contacto", args=[99])).status_code == 404


def test_la_entrada_de_zoonosis_muestra_los_caniles(client, zoonosis):
    caniles.actualizar(zoonosis, animales_en_adopcion=12, capacidad_recibir=3)

    html = ver(client, crear("Zoonosis", Tipo.ZOONOSIS))

    assert "Mascotas en adopción" in html
    assert "Mascotas en adopción" not in ver(client, crear("Clínica Sur"))


def test_la_entrada_de_zoonosis_ofrece_actualizar_los_caniles_a_quien_puede(client, zoonosis):
    contacto = crear("Zoonosis", Tipo.ZOONOSIS)
    enlace = f'href="{reverse("contenidos:actualizar_caniles")}"'
    assert enlace not in ver(client, contacto)

    client.force_login(zoonosis)

    assert enlace in ver(client, contacto)
    assert enlace not in ver(client, crear())


def test_la_entrada_de_zoonosis_avisa_si_no_hay_estado(client):
    html = ver(client, crear("Zoonosis", Tipo.ZOONOSIS))

    assert "Zoonosis todavía no informó el estado de los caniles." in html
