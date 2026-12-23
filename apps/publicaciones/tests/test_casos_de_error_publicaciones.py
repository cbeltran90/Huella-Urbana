"""Casos de error y de permisos de publicaciones y moderación (módulo B) sin recorrer antes."""

import numpy as np
import pytest
from django.contrib.auth.models import AnonymousUser
from django.urls import reverse
from model_bakery import baker

from apps.adopcion.models import Adopcion
from apps.cuentas.models import EstadoCuenta, Rol
from apps.fichas.models import Coincidencia, FichaAnimal
from apps.imagenes.procesamiento import ImagenInvalida
from apps.moderacion import duplicados, reportes
from apps.moderacion import resolucion as resolucion_de_reportes
from apps.moderacion.models import ReporteModeracion, SugerenciaFusion
from apps.publicaciones import resolucion, servicios, vinculacion
from apps.publicaciones.models import Publicacion
from apps.publicaciones.templatetags.navegacion import coincidencias_pendientes

from .conftest import crear_imagen, hacer_publicacion

pytestmark = pytest.mark.django_db

Tipo, Estado = Publicacion.Tipo, Publicacion.Estado
EstadoSugerencia = SugerenciaFusion.Estado
CLAVE = "clave-de-prueba-1"


@pytest.fixture
def moderadora(django_user_model):
    return django_user_model.objects.create_user(
        "mod@ejemplo.com", "Moderadora", CLAVE, estado_cuenta=EstadoCuenta.ACTIVA, rol=Rol.MODERADOR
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


def fallar_con(error):
    def _funcion(*args, **kwargs):
        raise error

    return _funcion


# --- una foto inválida no deja a medias ninguna publicación ---

FORMULARIOS = {
    "extravio": (
        "publicar_extravio",
        "publicar_extravio",
        lambda: {
            "especie": "perro",
            "nombre": "Firulais",
            "color": "negro",
            "foto": crear_imagen(),
        },
    ),
    "hallazgo": (
        "publicar_hallazgo",
        "publicar_hallazgo",
        lambda: {
            "especie": "perro",
            "tamano": "mediano",
            "color": "marrón",
            "latitud": -54.8033,
            "longitud": -68.3012,
            "foto": crear_imagen(),
        },
    ),
    "peligroso": (
        "publicar_peligroso",
        "publicar_peligroso",
        lambda: {
            "foto": crear_imagen(),
            "latitud": -54.8,
            "longitud": -68.3,
            "cantidad_estimada": 3,
            "especie": "perro",
        },
    ),
    "silvestre": (
        "publicar_silvestre",
        "publicar_silvestre",
        lambda: {
            "foto": crear_imagen(),
            "latitud": -54.8,
            "longitud": -68.3,
            "cantidad_estimada": 2,
            "descripcion": "Parece un zorro",
        },
    ),
    "adopcion": (
        "alta_adopcion",
        "alta_en_adopcion",
        lambda: {"especie": "perro", "nombre": "Firulais", "fotos": [crear_imagen()]},
    ),
}


@pytest.mark.parametrize("formulario", list(FORMULARIOS))
def test_una_foto_invalida_se_avisa_en_el_formulario(
    formulario, entrar, ana, con_domicilio, monkeypatch
):
    vista, funcion, datos = FORMULARIOS[formulario]
    monkeypatch.setattr(servicios, funcion, fallar_con(ImagenInvalida("La foto no sirve")))

    respuesta = entrar(ana).post(reverse(f"publicaciones:{vista}"), datos())

    assert respuesta.status_code == 200
    assert "La foto no sirve" in respuesta.content.decode()
    assert not Publicacion.objects.exists()


def test_un_peligroso_de_un_solo_animal_queda_con_su_ficha(entrar, ana):
    datos = {
        "foto": crear_imagen(),
        "latitud": -54.8,
        "longitud": -68.3,
        "cantidad_estimada": 1,
        "especie": "perro",
    }

    respuesta = entrar(ana).post(reverse("publicaciones:publicar_peligroso"), datos)

    assert respuesta.status_code == 302
    assert Publicacion.objects.get(tipo=Tipo.PELIGROSO).ficha_id is not None


# --- coincidencias (CU-48) ---


def test_quien_no_decide_no_responde_una_coincidencia(entrar, ana, beto):
    ficha = hacer_ficha(ana)
    coincidencia = baker.make(
        Coincidencia,
        publicacion=hacer_publicacion(ana, tipo=Tipo.HALLAZGO),
        ficha=ficha,
        elegida_por_autor=True,
    )
    url = reverse("publicaciones:responder_coincidencia", args=[coincidencia.pk])

    assert entrar(beto).post(url, {"accion": "confirmar"}).status_code == 403
    coincidencia.refresh_from_db()
    assert coincidencia.decision_responsable == Coincidencia.Decision.PENDIENTE


def test_sin_sesion_no_hay_coincidencias_pendientes():
    assert vinculacion.pendientes_para(AnonymousUser()).count() == 0
    assert coincidencias_pendientes({}) == 0


def test_no_se_crea_la_ficha_de_un_extravio_sin_autor(moderadora):
    publicacion = hacer_publicacion(None, tipo=Tipo.EXTRAVIO)

    with pytest.raises(ValueError):
        vinculacion.crear_ficha_desde_publicacion(publicacion, moderadora)

    publicacion.refresh_from_db()
    assert publicacion.ficha_id is None


# --- confirmar al dueño (CU-14, 2A) ---


@pytest.fixture
def hallada_por_beto(ana, beto):
    ficha = baker.make(
        FichaAnimal,
        especie="perro",
        estado=FichaAnimal.Estado.SIN_RESPONSABLE,
        responsable=None,
        cuidador=beto,
        es_privada=False,
    )
    extravio = hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha)
    return ficha, extravio


def test_quien_la_tiene_a_cargo_ve_la_pantalla_de_confirmacion(entrar, beto, hallada_por_beto):
    _, extravio = hallada_por_beto

    respuesta = entrar(beto).get(reverse("publicaciones:confirmar_dueno", args=[extravio.pk]))

    assert respuesta.status_code == 200


def test_quien_reclama_no_puede_confirmarse_a_si_mismo(entrar, ana, hallada_por_beto):
    _, extravio = hallada_por_beto

    respuesta = entrar(ana).get(reverse("publicaciones:confirmar_dueno", args=[extravio.pk]))

    assert respuesta.status_code == 403


def test_un_extravio_que_no_es_del_caso_da_404(entrar, ana, beto, hallada_por_beto):
    ficha, _ = hallada_por_beto
    cerrado = hacer_publicacion(ana, tipo=Tipo.EXTRAVIO, ficha=ficha, estado=Estado.RESUELTA)

    respuesta = entrar(beto).get(reverse("publicaciones:confirmar_dueno", args=[cerrado.pk]))

    assert respuesta.status_code == 404


def test_el_servicio_tampoco_deja_confirmar_a_quien_no_la_tiene_a_cargo(ana, hallada_por_beto):
    ficha, extravio = hallada_por_beto

    with pytest.raises(PermissionError):
        resolucion.confirmar_dueno(ficha, extravio, ana)


# --- administración de publicaciones ---


def test_eliminar_publicaciones_ya_eliminadas_avisa(client, ana, django_user_model):
    administrador = django_user_model.objects.create_superuser(
        "admin@ejemplo.com", "Administradora", CLAVE
    )
    client.force_login(administrador, backend="django.contrib.auth.backends.ModelBackend")
    eliminada = hacer_publicacion(ana, estado=Estado.ELIMINADA)

    respuesta = client.post(
        reverse("admin:publicaciones_publicacion_changelist"),
        {"action": "eliminar_publicacion", "_selected_action": [eliminada.pk]},
        follow=True,
    )

    assert "Esas publicaciones ya estaban eliminadas." in respuesta.content.decode()


# --- reportes (CU-44, CU-45) ---


@pytest.fixture
def reporte(ana, beto):
    publicacion = hacer_publicacion(ana, tipo=Tipo.PELIGROSO)
    return reportes.reportar(beto, publicacion, ReporteModeracion.Motivo.FALSO)


def test_solo_un_moderador_resuelve_un_reporte(reporte, ana):
    with pytest.raises(PermissionError):
        resolucion_de_reportes.resolver_reporte(reporte, ana, eliminar=True)

    reporte.refresh_from_db()
    assert reporte.estado == ReporteModeracion.Estado.PENDIENTE


def test_no_se_sanciona_a_un_autor_que_ya_no_tiene_cuenta(beto, moderadora):
    publicacion = hacer_publicacion(None, tipo=Tipo.PELIGROSO)
    reporte = reportes.reportar(beto, publicacion, ReporteModeracion.Motivo.FALSO)

    with pytest.raises(resolucion_de_reportes.ResolucionNoPermitida, match="ya no existe"):
        resolucion_de_reportes.resolver_reporte(
            reporte,
            moderadora,
            medida=resolucion_de_reportes.Medida.SUSPENSION,
            motivo="Datos falsos",
        )

    reporte.refresh_from_db()
    assert reporte.estado == ReporteModeracion.Estado.PENDIENTE


# --- fichas duplicadas (CU-46) ---


@pytest.fixture
def sugerencia(ana, beto):
    una, otra = hacer_ficha(ana), hacer_ficha(beto)
    duplicados.detectar_duplicados(otra)
    return SugerenciaFusion.objects.get(ficha_a=una, ficha_b=otra)


def test_solo_un_moderador_resuelve_una_sugerencia(sugerencia, ana):
    with pytest.raises(PermissionError):
        duplicados.descartar(sugerencia, ana)
    with pytest.raises(PermissionError):
        duplicados.fusionar(sugerencia, ana, sugerencia.ficha_a)

    sugerencia.refresh_from_db()
    assert sugerencia.estado == EstadoSugerencia.PENDIENTE


def test_la_principal_tiene_que_ser_una_de_las_dos(sugerencia, moderadora, ana):
    ajena = hacer_ficha(ana, color="blanco")

    with pytest.raises(duplicados.SugerenciaNoResoluble, match="Elegí una"):
        duplicados.fusionar(sugerencia, moderadora, ajena)


def test_si_la_fusion_no_esta_permitida_se_muestra_el_motivo(sugerencia, moderadora, ana):
    Adopcion.objects.create(ficha=sugerencia.ficha_b, adoptante=ana)

    with pytest.raises(duplicados.SugerenciaNoResoluble, match="adoptada"):
        duplicados.fusionar(sugerencia, moderadora, sugerencia.ficha_a)

    sugerencia.refresh_from_db()
    assert sugerencia.estado == EstadoSugerencia.PENDIENTE


def test_fichas_sin_nada_en_comun_no_se_sugieren(ana, beto):
    hacer_ficha(ana, nombre="Luna", tamano="chico", raza="caniche", color="negro")
    otra = hacer_ficha(beto, nombre="Max", tamano="grande", raza="labrador", color="blanco")

    assert duplicados.detectar_duplicados(otra) == 0
    assert not SugerenciaFusion.objects.exists()


def test_un_solo_atributo_en_comun_sin_fotos_no_alcanza(ana, beto):
    hacer_ficha(ana, nombre="Luna", tamano="chico", raza="caniche", color="negro")
    otra = hacer_ficha(beto, nombre="Max", tamano="grande", raza="labrador", color="negro")

    assert duplicados.detectar_duplicados(otra) == 0


def test_un_atributo_en_comun_y_fotos_parecidas_se_sugiere(ana, beto, monkeypatch):
    una = hacer_ficha(ana, nombre="Luna", tamano="chico", raza="caniche", color="negro")
    otra = hacer_ficha(beto, nombre="Max", tamano="grande", raza="labrador", color="negro")
    monkeypatch.setattr(duplicados, "_embeddings", lambda ficha: [np.ones(4, dtype=np.float32) / 2])

    assert duplicados.detectar_duplicados(otra) == 1

    sugerencia = SugerenciaFusion.objects.get()
    assert (sugerencia.ficha_a, sugerencia.ficha_b) == (una, otra)
    assert sugerencia.similitud == pytest.approx(1.0)


def test_una_ficha_sin_especie_o_ya_fusionada_no_busca_duplicados(ana):
    principal = hacer_ficha(ana)

    assert duplicados.detectar_duplicados(hacer_ficha(ana, especie="")) == 0
    assert duplicados.detectar_duplicados(hacer_ficha(ana, fusionada_en=principal)) == 0


def test_si_la_busqueda_falla_no_interrumpe_a_quien_la_dispara(ana, monkeypatch):
    monkeypatch.setattr(duplicados, "_detectar", fallar_con(RuntimeError("se cayó")))

    assert duplicados.detectar_duplicados(hacer_ficha(ana)) == 0


# --- representaciones en texto (se ven en el admin) ---


def test_las_representaciones_en_texto(ana, beto, sugerencia, reporte):
    publicacion = hacer_publicacion(ana, tipo=Tipo.HALLAZGO)
    ficha = hacer_ficha(beto, color="gris")
    coincidencia = baker.make(Coincidencia, publicacion=publicacion, ficha=ficha)

    assert str(coincidencia) == f"{publicacion.pk} ~ {ficha.pk}"
    assert str(reporte).startswith(f"Reporte {reporte.pk}")
    assert str(sugerencia) == (
        f"Sugerencia {sugerencia.pk}: fichas {sugerencia.ficha_a_id} y {sugerencia.ficha_b_id}"
    )
