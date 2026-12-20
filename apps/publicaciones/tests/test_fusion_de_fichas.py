import pytest
from constance.test import override_config
from django.urls import reverse
from model_bakery import baker

from apps.cuentas.models import Rol
from apps.fichas import servicios
from apps.fichas.models import FichaAnimal
from apps.imagenes.servicios import registrar_fotografia
from apps.moderacion import duplicados, reportes
from apps.moderacion.models import ReporteModeracion, SugerenciaFusion
from apps.notificaciones.models import Notificacion
from apps.publicaciones.models import Publicacion
from apps.transito.models import Postulacion

from .conftest import crear_imagen, hacer_publicacion

pytestmark = pytest.mark.django_db

Estado = SugerenciaFusion.Estado
Tipo = Publicacion.Tipo


@pytest.fixture
def moderadora(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com",
        "Moderadora",
        "clave-de-prueba-1",
        estado_cuenta="activa",
        rol=Rol.MODERADOR,
    )


def hacer_ficha(responsable, **campos):
    datos = {
        "nombre": "Luna",
        "especie": "perro",
        "tamano": "mediano",
        "raza": "mestizo",
        "color": "negro",
        "estado": FichaAnimal.Estado.REGISTRADO,
        "es_privada": False,
    }
    return baker.make(FichaAnimal, responsable=responsable, **{**datos, **campos})


@pytest.fixture
def sugerencia(ana, beto):
    una, otra = hacer_ficha(ana), hacer_ficha(beto)
    duplicados.detectar_duplicados(otra)
    return SugerenciaFusion.objects.get(ficha_a=una, ficha_b=otra)


def abrir(cliente, sugerencia):
    return cliente.get(reverse("moderacion:fusion", args=[sugerencia.pk]))


def resolver(cliente, sugerencia, **datos):
    return cliente.post(reverse("moderacion:fusion", args=[sugerencia.pk]), datos)


def test_dos_fichas_muy_parecidas_quedan_sugeridas_una_sola_vez(ana, beto):
    una, otra = hacer_ficha(ana), hacer_ficha(beto)

    assert duplicados.detectar_duplicados(otra) == 1
    assert duplicados.detectar_duplicados(otra) == 0
    sugerencia = SugerenciaFusion.objects.get()
    assert (sugerencia.ficha_a, sugerencia.ficha_b) == (una, otra)
    assert sugerencia.atributos == 4


def test_pocas_coincidencias_o_otra_especie_no_se_sugieren(ana, beto):
    hacer_ficha(ana)
    poco = hacer_ficha(beto, nombre="Max", raza="caniche", color="negro")
    gato = hacer_ficha(beto, especie="gato")

    assert duplicados.detectar_duplicados(poco) == 0
    assert duplicados.detectar_duplicados(gato) == 0


def test_al_crear_una_ficha_se_buscan_duplicados(ana, beto):
    hacer_ficha(ana)
    datos = {
        "nombre": "Luna",
        "especie": "perro",
        "tamano": "mediano",
        "raza": "mestizo",
        "color": "negro",
    }

    servicios.crear_ficha(beto, datos)

    assert SugerenciaFusion.objects.count() == 1


def test_la_cola_es_solo_de_moderadores(entrar, sugerencia, ana, moderadora):
    url = reverse("moderacion:fusiones")

    assert entrar(ana).get(url).status_code == 404
    assert entrar(moderadora).get(url).status_code == 200
    assert abrir(entrar(ana), sugerencia).status_code == 404
    assert abrir(entrar(moderadora), sugerencia).status_code == 200


def test_fusionar_pasa_fotos_y_publicaciones_a_la_principal(entrar, sugerencia, moderadora):
    principal, sobrante = sugerencia.ficha_a, sugerencia.ficha_b
    registrar_fotografia(archivo=crear_imagen(), ficha=sobrante)
    extravio = hacer_publicacion(sobrante.responsable, tipo=Tipo.EXTRAVIO, ficha=sobrante)

    resolver(entrar(moderadora), sugerencia, principal=str(principal.pk))

    sugerencia.refresh_from_db()
    sobrante.refresh_from_db()
    extravio.refresh_from_db()
    assert sugerencia.estado == Estado.FUSIONADA
    assert sugerencia.principal == principal
    assert sugerencia.resuelta_por == moderadora
    assert sobrante.fusionada_en == principal
    assert extravio.ficha == principal
    assert principal.fotografias.count() == 1


def test_no_son_duplicadas_descarta_y_no_vuelve_a_sugerirse(entrar, sugerencia, moderadora):
    resolver(entrar(moderadora), sugerencia, descartar="1")

    sugerencia.refresh_from_db()
    assert sugerencia.estado == Estado.DESCARTADA
    assert duplicados.detectar_duplicados(sugerencia.ficha_b) == 0
    assert SugerenciaFusion.objects.count() == 1


def test_si_las_dos_tienen_tramite_no_se_fusiona(entrar, sugerencia, moderadora):
    for ficha in (sugerencia.ficha_a, sugerencia.ficha_b):
        hacer_publicacion(ficha.responsable, tipo=Tipo.ADOPCION, ficha=ficha)

    respuesta = resolver(entrar(moderadora), sugerencia, principal=str(sugerencia.ficha_a_id))

    sugerencia.refresh_from_db()
    assert "Las dos fichas tienen un trámite en curso" in respuesta.content.decode()
    assert sugerencia.estado == Estado.PENDIENTE
    assert not FichaAnimal.objects.filter(fusionada_en__isnull=False).exists()


def test_si_solo_la_fusionada_tiene_tramite_hay_que_conservar_esa(entrar, sugerencia, moderadora):
    con_tramite = sugerencia.ficha_b
    hacer_publicacion(con_tramite.responsable, tipo=Tipo.ADOPCION, ficha=con_tramite)
    cliente = entrar(moderadora)

    respuesta = resolver(cliente, sugerencia, principal=str(sugerencia.ficha_a_id))
    assert "conservala a ella como principal" in respuesta.content.decode()

    resolver(cliente, sugerencia, principal=str(con_tramite.pk))
    sugerencia.refresh_from_db()
    assert sugerencia.estado == Estado.FUSIONADA


def test_las_postulaciones_pendientes_pasan_si_la_principal_esta_en_adopcion(
    ana, beto, moderadora, sugerencia
):
    principal, sobrante = sugerencia.ficha_a, sugerencia.ficha_b
    FichaAnimal.objects.filter(pk=principal.pk).update(estado=FichaAnimal.Estado.EN_ADOPCION)
    principal.refresh_from_db()
    postulacion = baker.make(
        Postulacion, ficha=sobrante, usuario=ana, estado=Postulacion.Estado.PENDIENTE
    )

    duplicados.fusionar(sugerencia, moderadora, principal)

    postulacion.refresh_from_db()
    assert postulacion.ficha == principal
    assert postulacion.estado == Postulacion.Estado.PENDIENTE


def test_las_postulaciones_se_descartan_y_se_avisa_si_la_principal_no_esta_en_adopcion(
    ana, moderadora, sugerencia
):
    principal, sobrante = sugerencia.ficha_a, sugerencia.ficha_b
    postulacion = baker.make(
        Postulacion, ficha=sobrante, usuario=ana, estado=Postulacion.Estado.PENDIENTE
    )

    duplicados.fusionar(sugerencia, moderadora, principal)

    postulacion.refresh_from_db()
    assert postulacion.estado == Postulacion.Estado.DESCARTADA
    aviso = Notificacion.objects.get(usuario=ana)
    assert aviso.tipo == Notificacion.Tipo.RESULTADO_POSTULACION


def test_las_otras_sugerencias_de_la_fusionada_se_cierran(ana, beto, moderadora, sugerencia):
    tercera = hacer_ficha(ana)
    duplicados.detectar_duplicados(tercera)
    assert SugerenciaFusion.objects.filter(estado=Estado.PENDIENTE).count() == 3

    duplicados.fusionar(sugerencia, moderadora, sugerencia.ficha_a)

    assert SugerenciaFusion.objects.filter(estado=Estado.PENDIENTE).count() == 1


def test_una_sugerencia_resuelta_no_se_resuelve_dos_veces(entrar, sugerencia, moderadora):
    cliente = entrar(moderadora)
    resolver(cliente, sugerencia, descartar="1")

    respuesta = resolver(cliente, sugerencia, principal=str(sugerencia.ficha_a_id))

    assert "ya fue resuelta" in respuesta.content.decode()
    sugerencia.refresh_from_db()
    assert sugerencia.estado == Estado.DESCARTADA


def test_la_resolucion_de_reportes_muestra_los_dias_del_parametro_y_no_la_advertencia(
    entrar, ana, beto, moderadora
):
    reporte = reportes.reportar(
        beto, hacer_publicacion(ana, tipo=Tipo.PELIGROSO), ReporteModeracion.Motivo.FALSO
    )
    url = reverse("moderacion:reporte", args=[reporte.pk])

    with override_config(DIAS_PRIMERA_SUSPENSION=10):
        contenido = entrar(moderadora).get(url).content.decode()

    assert "10 días la primera vez" in contenido
    assert "Advertencia" not in contenido
