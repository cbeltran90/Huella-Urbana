"""Recorridos completos por el panel de moderación, encadenando varias pantallas como lo haría
un moderador. Cada paso por separado tiene sus propios tests; acá se prueba que funcionen juntos.
"""

import pytest
from django.test import Client
from django.urls import reverse

from apps.cuentas.models import EstadoCuenta, Rol, Usuario
from apps.denuncias.models import DenunciaMaltrato
from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.imagenes.tests.conftest import crear_imagen
from apps.transito.models import PerfilTransito

CLAVE = "clave-de-prueba-1"
BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"

pytestmark = pytest.mark.django_db


def crear(email, nombre, rol=Rol.REGISTRADO):
    return Usuario.objects.create_user(
        email, nombre, CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=rol
    )


def sesion(usuario):
    """Un navegador aparte con la sesión de esa persona."""
    navegador = Client()
    navegador.force_login(usuario, backend=BACKEND_MODELO)
    return navegador


@pytest.fixture
def moderador(client):
    usuario = crear("mod@example.com", "Moderadora", Rol.MODERADOR)
    client.force_login(usuario, backend=BACKEND_MODELO)
    return usuario


@pytest.fixture(autouse=True)
def media_temporal(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


def test_suspender_una_cuenta_y_levantarle_la_sancion(client, moderador):
    ana = crear("ana@example.com", "Ana")
    navegador_de_ana = sesion(ana)

    encontradas = client.get(reverse("panel:usuarios"), {"q": "ana@"}).context["usuarios"]
    assert [cuenta.pk for cuenta in encontradas] == [ana.pk]

    respuesta = client.post(
        reverse("panel:suspender", args=[ana.pk]),
        {"tipo": "temporal", "motivo": "Insultos en una publicación"},
    )
    assert respuesta["Location"].endswith("?hecho=suspendida")

    # A Ana se le cierra la sesión y ve la suspensión.
    assert navegador_de_ana.get(reverse("denuncias:denunciar")).status_code == 403
    assert "_auth_user_id" not in navegador_de_ana.session

    vigentes = client.get(reverse("panel:sanciones")).context["sanciones"]
    assert [sancion.usuario for sancion in vigentes] == [ana]

    respuesta = client.post(reverse("panel:levantar", args=[ana.pk]))
    assert respuesta["Location"].endswith("?hecho=levantada")
    assert not list(client.get(reverse("panel:sanciones")).context["sanciones"])

    # Ana puede volver a entrar.
    ingreso = Client().post(
        reverse("cuentas:login"), {"username": "ana@example.com", "password": CLAVE}
    )
    assert ingreso.status_code == 302


def test_una_denuncia_enviada_aparece_en_el_historial(client, moderador):
    ana = crear("ana@example.com", "Ana")
    navegador_de_ana = sesion(ana)

    navegador_de_ana.post(
        reverse("denuncias:denunciar"),
        {
            "descripcion": "Perro atado al sol, sin agua",
            "latitud": -54.8,
            "longitud": -68.3,
            "fotos": [crear_imagen()],
        },
    )
    denuncia = DenunciaMaltrato.objects.get()
    navegador_de_ana.post(
        reverse("denuncias:declarar_envio", args=[denuncia.pk]),
        {"codigo_seguimiento": "CAV-2026-0042"},
    )

    declaradas = client.get(reverse("panel:denuncias"), {"envio": "declaradas"})
    sin_declarar = client.get(reverse("panel:denuncias"), {"envio": "sin_declarar"})

    assert list(declaradas.context["denuncias"]) == [denuncia]
    contenido = declaradas.content.decode()
    assert "CAV-2026-0042" in contenido
    foto = denuncia.fotografias.get()
    assert reverse("imagenes:privada", args=[foto.pk]) in contenido
    assert not list(sin_declarar.context["denuncias"])


def test_aprobar_una_foto_la_pasa_a_ya_revisadas(client, moderador):
    carla = crear("carla@example.com", "Carla")
    ficha = FichaAnimal.objects.create(nombre="Bruno", especie="perro")
    marcada = Fotografia.objects.create(
        archivo="fotos/x.jpg",
        hash_sha256="a" * 64,
        motivo_revision=Fotografia.MotivoRevision.SIN_ANIMAL,
        ficha=ficha,
        subida_por=carla,
    )

    cola = client.get(reverse("panel:imagenes")).context["fotos"]
    assert [item["foto"] for item in cola] == [marcada]

    client.post(reverse("panel:resolver_imagen", args=[marcada.pk]), {"accion": "aprobar"})

    assert not client.get(reverse("panel:imagenes")).context["fotos"]
    revisadas = client.get(reverse("panel:imagenes"), {"ver": "revisadas"})
    assert list(revisadas.context["revisadas"]) == [marcada]
    assert "Aprobada por Moderadora" in revisadas.content.decode()


def test_retirar_el_rol_de_hogar_se_ve_en_la_cuenta_y_en_el_listado(client, moderador):
    lucia = crear("lucia@example.com", "Lucia")
    PerfilTransito.objects.create(
        usuario=lucia,
        especies_aceptadas="perro",
        tamano_maximo="grande",
        duracion_maxima_dias=30,
        cupo_declarado=1,
    )
    enlace_al_hogar = f'href="{reverse("panel:hogar", args=[lucia.pk])}"'
    cuenta = reverse("panel:usuario", args=[lucia.pk])
    assert enlace_al_hogar in client.get(cuenta).content.decode()

    client.get(reverse("panel:retirar_rol", args=[lucia.pk]))
    respuesta = client.post(reverse("panel:retirar_rol", args=[lucia.pk]))

    assert respuesta["Location"].endswith("?hecho=retirado")
    assert client.get(cuenta).context["es_hogar"] is False
    assert enlace_al_hogar not in client.get(cuenta).content.decode()
    sin_rol = client.get(reverse("panel:hogares"), {"estado": "sin_rol"}).context["hogares"]
    assert [perfil.usuario for perfil in sin_rol] == [lucia]
