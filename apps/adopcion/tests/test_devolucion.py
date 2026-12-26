from datetime import timedelta

import pytest
from django.utils import timezone
from model_bakery import baker

from apps.adopcion import devolucion
from apps.adopcion.models import Adopcion, Devolucion
from apps.busquedas.models import BusquedaGuardada
from apps.cuentas.eliminacion import eliminar_cuenta
from apps.cuentas.models import Domicilio, Rol, Sancion
from apps.fichas.models import FichaAnimal
from apps.notificaciones.models import Notificacion
from apps.publicaciones.models import Publicacion
from apps.transito.models import Alojamiento, PerfilTransito
from apps.transito.servicios import cupo_libre

from .conftest import PUNTO, con_perfil, hacer_ficha

Estado = FichaAnimal.Estado
CONTACTO = "Marta, 2901 555555"

pytestmark = pytest.mark.django_db


def adoptada(adoptante, entrego=None, **campos):
    """Una ficha ya adoptada: registrada, privada y a nombre de quien la adoptó."""
    datos = {"nombre": "Lola", "es_privada": True, **campos}
    ficha = hacer_ficha(Estado.REGISTRADO, responsable=adoptante, **datos)
    Adopcion.objects.create(ficha=ficha, adoptante=adoptante, entregado_por=entrego)
    return ficha


def con_domicilio(usuario):
    Domicilio.objects.create(usuario=usuario, ubicacion=PUNTO, ubicacion_desplazada=PUNTO)
    return usuario


def suspender(usuario):
    baker.make(Sancion, usuario=usuario, tipo=Sancion.Tipo.PERMANENTE, fin=None)


def hacer_hogar(usuario, ficha, **campos):
    """El hogar de tránsito que alojaba a la mascota hasta que la adoptaron."""
    datos = {
        "especies_aceptadas": "perro,gato",
        "tamano_maximo": "grande",
        "duracion_maxima_dias": 30,
        "cupo_declarado": 1,
        "activo": True,
    }
    hogar = PerfilTransito.objects.create(usuario=usuario, **{**datos, **campos})
    baker.make(
        Alojamiento,
        ficha=ficha,
        hogar=hogar,
        fecha_fin_real=timezone.localdate(),
        motivo_fin=Alojamiento.MotivoFin.ADOPCION,
    )
    return hogar


# Vuelve con quien la entregó


def test_vuelve_a_adopcion_a_cargo_de_quien_la_entrego(ana, beto):
    con_domicilio(beto)
    ficha = adoptada(ana, beto)

    devolucion.registrar_devolucion(ficha, ana, "  Me mudo a un departamento ")

    ficha.refresh_from_db()
    assert ficha.estado == Estado.EN_ADOPCION
    assert (ficha.responsable, ficha.cuidador) == (None, beto)
    assert ficha.es_privada is False
    guardada = Devolucion.objects.get()
    assert guardada.adopcion == ficha.adopciones.get()
    assert guardada.motivo == "Me mudo a un departamento"


def test_se_publica_en_la_zona_de_quien_la_recibe(ana, beto):
    con_domicilio(beto)
    ficha = adoptada(ana, beto)

    devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    publicacion = ficha.publicaciones.get()
    assert publicacion.tipo == Publicacion.Tipo.ADOPCION
    assert publicacion.estado == Publicacion.Estado.VIGENTE
    assert (publicacion.autor, publicacion.domicilio) == (beto, beto.domicilio)


def test_si_quien_la_recibe_no_tiene_domicilio_se_usa_la_zona_del_adoptante(ana, beto):
    con_domicilio(ana)
    ficha = adoptada(ana, beto)

    devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    publicacion = ficha.publicaciones.get()
    assert publicacion.autor == beto
    assert publicacion.ubicacion == publicacion.ubicacion_desplazada
    assert publicacion.ubicacion != PUNTO
    assert not Domicilio.objects.filter(usuario=beto).exists()


def test_avisa_a_quien_la_recibe_con_el_motivo(ana, beto):
    con_domicilio(beto)
    ficha = adoptada(ana, beto)

    devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    aviso = Notificacion.objects.get(usuario=beto)
    assert aviso.titulo == "Lola vuelve a estar a tu cargo"
    assert "Me mudo" in aviso.mensaje
    assert aviso.ficha == ficha


def test_avisa_a_los_hogares_compatibles_y_a_quienes_buscan(
    ana, beto, carla, django_user_model, django_capture_on_commit_callbacks
):
    con_domicilio(beto)
    dario = django_user_model.objects.create_user(
        "dario@ejemplo.com", "Dario", "clave-de-prueba-1", estado_cuenta="activa"
    )
    hacer_hogar(dario, hacer_ficha(Estado.REGISTRADO))
    BusquedaGuardada.objects.create(usuario=carla, especie="perro")
    ficha = adoptada(ana, beto)

    with django_capture_on_commit_callbacks(execute=True):
        devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    tipos = Notificacion.Tipo
    assert Notificacion.objects.get(usuario=dario).tipo == tipos.COINCIDENCIA_TRANSITO
    assert Notificacion.objects.get(usuario=carla).tipo == tipos.COINCIDENCIA_BUSQUEDA


def test_la_pueden_adoptar_de_nuevo(ana, beto, carla):
    from apps.adopcion import eleccion, entrega, postulaciones

    con_domicilio(beto)
    con_perfil(carla)
    ficha = adoptada(ana, beto)
    devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    postulacion = postulaciones.postular_adopcion(carla, ficha, "2901 444444")
    eleccion.elegir_adoptante(postulacion, beto)
    entrega.concretar_adopcion(ficha, beto)

    ficha.refresh_from_db()
    assert (ficha.estado, ficha.responsable) == (Estado.REGISTRADO, carla)
    assert devolucion.puede_devolver(carla, ficha)
    assert not devolucion.puede_devolver(ana, ficha)


# Vuelve a un hogar de tránsito


def test_si_la_entrego_un_hogar_se_registra_otro_alojamiento(ana, beto):
    con_domicilio(beto)
    ficha = adoptada(ana, beto, vacunado=True)
    hacer_hogar(beto, ficha)

    devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    abierto = Alojamiento.objects.get(ficha=ficha, fecha_fin_real__isnull=True)
    hoy = timezone.localdate()
    assert abierto.hogar.usuario == beto
    assert (abierto.fecha_ingreso, abierto.fecha_fin_prevista) == (hoy, hoy + timedelta(days=30))
    assert abierto.vacunado_al_ingreso is True
    assert abierto.castrado_al_ingreso is False
    ficha.refresh_from_db()
    assert (ficha.estado, ficha.cuidador) == (Estado.EN_ADOPCION, beto)


def test_el_cupo_completo_no_impide_que_vuelva_al_hogar(ana, beto):
    con_domicilio(beto)
    ficha = adoptada(ana, beto)
    hogar = hacer_hogar(beto, ficha, cupo_declarado=1)
    baker.make(Alojamiento, hogar=hogar, fecha_fin_real=None)

    devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    assert Alojamiento.objects.filter(hogar=hogar, fecha_fin_real__isnull=True).count() == 2
    assert cupo_libre(hogar) == 0


def test_si_la_entrego_un_particular_no_se_registra_un_alojamiento(ana, beto):
    con_domicilio(beto)
    hacer_hogar(beto, hacer_ficha(Estado.REGISTRADO))
    ficha = adoptada(ana, beto)

    devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    assert not ficha.alojamientos.exists()


# Quedó con otra persona, fuera de la app (5A)


def test_puede_quedar_con_alguien_sin_cuenta(ana, beto):
    con_domicilio(ana)
    ficha = adoptada(ana, beto)

    devolucion.registrar_devolucion(ficha, ana, "Me mudo", contacto=f" {CONTACTO} ")

    ficha.refresh_from_db()
    assert ficha.estado == Estado.EN_ADOPCION
    assert (ficha.responsable, ficha.cuidador) == (None, None)
    assert ficha.cuidador_contacto == CONTACTO
    publicacion = ficha.publicaciones.get()
    assert publicacion.autor == ana
    assert publicacion.ubicacion != PUNTO
    assert not Notificacion.objects.filter(usuario=beto).exists()


def test_si_nadie_la_entrego_hay_que_decir_con_quien_queda(ana):
    con_domicilio(ana)
    ficha = adoptada(ana)

    with pytest.raises(devolucion.DevolucionNoPermitida, match="quién"):
        devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    assert devolucion.quien_la_recibe(ficha) is None
    assert not Devolucion.objects.exists()


def test_una_cuenta_eliminada_no_la_recibe(ana, beto):
    ficha = adoptada(ana, beto)
    eliminar_cuenta(beto)

    assert devolucion.quien_la_recibe(ficha) is None


def test_una_cuenta_suspendida_no_la_recibe(ana, beto):
    ficha = adoptada(ana, beto)
    suspender(beto)

    assert devolucion.quien_la_recibe(ficha) is None


def test_quien_dejo_de_ser_hogar_de_transito_no_la_recibe(ana, beto):
    ficha = adoptada(ana, beto)
    hacer_hogar(beto, ficha, activo=False)

    assert devolucion.quien_la_recibe(ficha) is None


# Sin ningún domicilio


def test_sin_domicilios_pide_el_punto(ana, beto):
    ficha = adoptada(ana, beto)

    with pytest.raises(devolucion.UbicacionInvalida):
        devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    ficha.refresh_from_db()
    assert (ficha.estado, ficha.responsable) == (Estado.REGISTRADO, ana)
    assert not Devolucion.objects.exists()


def test_sin_domicilios_se_publica_cerca_del_punto_indicado(ana, beto):
    ficha = adoptada(ana, beto)

    devolucion.registrar_devolucion(ficha, ana, "Me mudo", punto=PUNTO)

    assert ficha.publicaciones.get().ubicacion != PUNTO
    assert not Domicilio.objects.exists()


# Quién puede y con qué datos


def test_sin_motivo_no_se_devuelve(ana, beto):
    con_domicilio(beto)
    ficha = adoptada(ana, beto)

    with pytest.raises(devolucion.DevolucionNoPermitida, match="motivo"):
        devolucion.registrar_devolucion(ficha, ana, "   ")

    assert not Devolucion.objects.exists()


def test_solo_la_devuelve_quien_la_adopto(ana, beto, carla):
    carla.rol = Rol.MODERADOR
    carla.save()
    ficha = adoptada(ana, beto)

    assert devolucion.puede_devolver(ana, ficha)
    for otra in (beto, carla):
        assert not devolucion.puede_devolver(otra, ficha)
        with pytest.raises(devolucion.DevolucionNoPermitida):
            devolucion.registrar_devolucion(ficha, otra, "Me mudo")


def test_una_mascota_propia_no_se_devuelve(ana):
    ficha = hacer_ficha(Estado.REGISTRADO, responsable=ana)

    assert not devolucion.puede_devolver(ana, ficha)


def test_no_se_devuelve_dos_veces(ana, beto):
    con_domicilio(beto)
    ficha = adoptada(ana, beto)
    devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    with pytest.raises(devolucion.DevolucionNoPermitida):
        devolucion.registrar_devolucion(ficha, ana, "Me mudo")

    assert Devolucion.objects.count() == 1
