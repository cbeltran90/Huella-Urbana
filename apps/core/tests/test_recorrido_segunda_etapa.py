"""Recorrido por la web que une la búsqueda, la adopción, el favorito y la devolución."""

import pytest
from django.contrib.gis.geos import Point
from django.test import Client
from django.urls import reverse

from apps.adopcion.models import Adopcion
from apps.cuentas.models import Domicilio, EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.publicaciones.models import Publicacion

BACKEND_MODELO = "django.contrib.auth.backends.ModelBackend"
PUNTO = Point(-68.31129, -54.80670, srid=4326)

pytestmark = pytest.mark.django_db


def crear(nombre, **campos):
    usuario = Usuario.objects.create_user(
        f"{nombre.lower()}@ejemplo.com",
        nombre,
        "clave-de-prueba-1",
        estado_cuenta=EstadoCuenta.ACTIVA,
        **campos,
    )
    Domicilio.objects.create(usuario=usuario, ubicacion=PUNTO, ubicacion_desplazada=PUNTO)
    return usuario


def entrar(usuario):
    cliente = Client()
    cliente.force_login(usuario, backend=BACKEND_MODELO)
    return cliente


def titulos(cliente):
    html = cliente.get(reverse("notificaciones:mis_avisos"))
    return {aviso.titulo for aviso in html.context["avisos"]}


def test_de_la_adopcion_a_la_devolucion(django_capture_on_commit_callbacks):
    beto, ana, carla, dario = (crear(nombre) for nombre in ("Beto", "Ana", "Carla", "Dario"))
    lola = FichaAnimal.objects.create(
        nombre="Lola", especie="perro", color="negro", responsable=ana, es_privada=True
    )
    Adopcion.objects.create(ficha=lola, adoptante=ana, entregado_por=beto)

    # Carla publica qué busca (CU-32).
    entrar(carla).post(reverse("busquedas:publicar"), {"especie": "perro", "color": "negro"})

    # Ana devuelve a Lola: vuelve con Beto y le avisa a Carla (CU-31 y CU-32).
    with django_capture_on_commit_callbacks(execute=True):
        entrar(ana).post(
            reverse("adopcion:devolver", args=[lola.pk]),
            {"motivo": "Me mudo", "destino": "entrego"},
        )
    assert "Lola vuelve a estar a tu cargo" in titulos(entrar(beto))
    assert "Hay una mascota como la que buscás" in titulos(entrar(carla))

    # Dario la ve disponible y la marca como favorita (CU-22).
    cliente = entrar(dario)
    assert "Lola" in cliente.get(reverse("publicaciones:disponibles")).content.decode()
    cliente.post(reverse("favoritos:marcar", args=[lola.pk]))
    assert "Lola" in cliente.get(reverse("favoritos:mis_favoritas")).content.decode()

    # Beto lee el motivo, elige a Carla y concreta la adopción: Dario se entera.
    lola.refresh_from_db()
    postulacion = lola.postulaciones.create(
        usuario=carla, tipo="adopcion", contacto="2901 444444", estado="pendiente"
    )
    cliente = entrar(beto)
    assert "Me mudo" in cliente.get(reverse("fichas:detalle", args=[lola.pk])).content.decode()
    cliente.post(reverse("adopcion:elegir", args=[postulacion.pk]), {"telefono": ""})
    with django_capture_on_commit_callbacks(execute=True):
        cliente.post(reverse("adopcion:concretar", args=[lola.pk]))

    lola.refresh_from_db()
    assert (lola.estado, lola.responsable) == (FichaAnimal.Estado.REGISTRADO, carla)
    assert "Lola ya no está en adopción" in titulos(entrar(dario))
    assert "Lola ya no está en adopción" not in titulos(entrar(carla))


def test_la_organizacion_consulta_pero_no_toca_publicaciones_ajenas():
    """CU-33 3A: ve las estadísticas y las fichas, pero no edita ni elimina."""
    beto = crear("Beto")
    ficha = FichaAnimal.objects.create(nombre="Lola", especie="perro", es_privada=False)
    publicacion = Publicacion.objects.create(
        tipo="extravio", autor=beto, ficha=ficha, ubicacion=PUNTO, especie="perro"
    )
    cliente = entrar(crear("Refugio", es_organizacion=True))

    assert "Lola" in cliente.get(reverse("estadisticas:fichas")).content.decode()
    editar = reverse("publicaciones:editar", args=[publicacion.pk])
    assert cliente.post(editar, {"descripcion": "Cambio"}).status_code == 404
    assert cliente.get(reverse("fichas:editar", args=[ficha.pk])).status_code == 403
    assert cliente.get(reverse("panel:publicaciones")).status_code == 404
    publicacion.refresh_from_db()
    assert (publicacion.estado, publicacion.descripcion) == (Publicacion.Estado.VIGENTE, "")
