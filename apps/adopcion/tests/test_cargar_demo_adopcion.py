from io import StringIO

import pytest
from django.core.management import call_command

from apps.adopcion import devolucion, eleccion
from apps.busquedas.models import BusquedaGuardada
from apps.favoritos.models import Favorito
from apps.fichas.models import FichaAnimal
from apps.notificaciones.models import Notificacion
from apps.transito import eleccion as eleccion_transito
from apps.transito import solicitud
from apps.transito.models import Postulacion

Estado = FichaAnimal.Estado

pytestmark = pytest.mark.django_db


def cargar():
    call_command("cargar_demo_adopcion", stdout=StringIO())


def ficha(nombre):
    return FichaAnimal.objects.get(nombre=nombre)


def pendientes(mascota, tipo):
    return mascota.postulaciones.filter(tipo=tipo, estado=Postulacion.Estado.PENDIENTE).count()


def test_cada_mascota_queda_en_su_paso_del_recorrido():
    cargar()

    assert ficha("Lola").estado == Estado.SIN_RESPONSABLE
    assert ficha("Toto").estado == Estado.EN_ADOPCION
    assert pendientes(ficha("Toto"), Postulacion.Tipo.TRANSITO) == 2
    assert eleccion_transito.hay_hogar_elegido(ficha("Nube"))
    assert ficha("Rocco").estado == Estado.EN_TRANSITO
    assert pendientes(ficha("Rocco"), Postulacion.Tipo.ADOPCION) == 2
    assert eleccion.elegida_de(ficha("Mora")).usuario.email == "ana@demo.huella.test"


def test_se_puede_correr_dos_veces_sin_duplicar():
    cargar()
    cargar()

    for nombre in ("Lola", "Toto", "Nube", "Rocco", "Mora", "Otto"):
        assert FichaAnimal.objects.filter(nombre=nombre).count() == 1


def test_carla_busca_un_perro_como_lola(django_capture_on_commit_callbacks):
    cargar()
    cargar()
    busqueda = BusquedaGuardada.objects.get()
    assert busqueda.usuario.email == "carla@demo.huella.test"
    lola = ficha("Lola")

    with django_capture_on_commit_callbacks(execute=True):
        solicitud.solicitar_transito(lola, lola.cuidador)

    aviso = Notificacion.objects.get(tipo=Notificacion.Tipo.COINCIDENCIA_BUSQUEDA)
    assert (aviso.usuario, aviso.ficha) == (busqueda.usuario, lola)


def test_ana_puede_devolver_a_otto_y_vuelve_con_lucia():
    cargar()
    otto = ficha("Otto")
    ana = otto.responsable
    assert ana.email == "ana@demo.huella.test"
    assert devolucion.puede_devolver(ana, otto)

    devolucion.registrar_devolucion(otto, ana, "Me mudo")

    assert otto.cuidador.email == "lucia@demo.huella.test"
    assert otto.alojamientos.filter(fecha_fin_real__isnull=True).count() == 1


def test_carla_tiene_a_toto_de_favorito():
    cargar()
    cargar()

    favorito = Favorito.objects.get()
    assert (favorito.usuario.email, favorito.ficha) == ("carla@demo.huella.test", ficha("Toto"))
