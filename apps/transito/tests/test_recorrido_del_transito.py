"""El tránsito de un animal de punta a punta: entra al hogar, se acerca el fin del plazo, se
publica para buscar relevo, el hogar extiende el plazo y al final se adopta.

Cada paso por separado tiene sus propios tests; acá se prueba que funcionen juntos. Para no
esperar días reales, el paso del tiempo se simula con la fecha que reciben los servicios.
"""

from datetime import timedelta

import pytest
from constance import config
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.adopcion import entrega
from apps.cuentas.models import Domicilio, EstadoCuenta, Usuario
from apps.fichas.models import FichaAnimal
from apps.notificaciones.models import Notificacion
from apps.publicaciones.models import Publicacion
from apps.transito import extension, ingreso, vencimiento
from apps.transito.models import Alojamiento, MovimientoPuntos, PerfilTransito, Postulacion

CLAVE = "clave-de-prueba-1"
PUNTO = Point(-68.3040, -54.8025, srid=4326)

pytestmark = pytest.mark.django_db


def crear_usuario(nombre):
    return Usuario.objects.create_user(
        f"{nombre}@example.com", nombre.title(), CLAVE, estado_cuenta=EstadoCuenta.ACTIVA
    )


def postular(usuario, ficha, estado):
    return Postulacion.objects.create(
        ficha=ficha,
        usuario=usuario,
        tipo=Postulacion.Tipo.ADOPCION,
        estado=estado,
        contacto="2901 444444",
    )


def test_del_ingreso_a_la_adopcion_pasando_por_el_relevo_y_la_extension():
    hoy = timezone.localdate()
    lucia = crear_usuario("lucia")
    PerfilTransito.objects.create(
        usuario=lucia,
        especies_aceptadas="perro",
        tamano_maximo="grande",
        duracion_maxima_dias=60,
        cupo_declarado=2,
    )
    Domicilio.objects.create(usuario=lucia, ubicacion=PUNTO, ubicacion_desplazada=PUNTO)
    ficha = FichaAnimal.objects.create(
        nombre="Toto",
        especie="perro",
        tamano="mediano",
        estado=FichaAnimal.Estado.EN_TRANSITO,
        es_privada=False,
        cuidador=lucia,
    )

    # Entra al hogar. Se simula que fue hace 20 días y que al plazo le quedan 10.
    alojamiento = ingreso.alojar_en_hogar(ficha, lucia)
    Alojamiento.objects.filter(pk=alojamiento.pk).update(
        fecha_ingreso=hoy - timedelta(days=20), fecha_fin_prevista=hoy + timedelta(days=10)
    )

    # A 10 días del fin, el hogar recibe el aviso y el animal sigue en tránsito.
    vencimiento.procesar_vencimientos(hoy)
    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_TRANSITO
    assert Notificacion.objects.filter(
        usuario=lucia, tipo=Notificacion.Tipo.VENCIMIENTO_PLAZO
    ).exists()

    # A 5 días del fin, se publica en adopción para buscar relevo; el animal sigue en el hogar.
    cinco_dias_despues = hoy + timedelta(days=5)
    vencimiento.procesar_vencimientos(cinco_dias_despues)
    ficha.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_ADOPCION
    assert Publicacion.objects.filter(
        ficha=ficha, tipo=Publicacion.Tipo.ADOPCION, estado=Publicacion.Estado.VIGENTE
    ).exists()
    ana = crear_usuario("ana")
    pendiente = postular(ana, ficha, Postulacion.Estado.PENDIENTE)

    # El hogar extiende el plazo: vuelve a tránsito y la postulación de Ana para adoptar
    # sigue vigente, porque en tránsito también se puede adoptar (informe 2.4).
    extension.extender_plazo(
        ficha, lucia, cinco_dias_despues + timedelta(days=20), hoy=cinco_dias_despues
    )
    ficha.refresh_from_db()
    pendiente.refresh_from_db()
    assert ficha.estado == FichaAnimal.Estado.EN_TRANSITO
    assert pendiente.estado == Postulacion.Estado.PENDIENTE
    assert not Notificacion.objects.filter(
        usuario=ana, tipo=Notificacion.Tipo.RESULTADO_POSTULACION
    ).exists()

    # Al final se adopta: el alojamiento se cierra y el hogar suma los puntos del tránsito.
    carla = crear_usuario("carla")
    postular(carla, ficha, Postulacion.Estado.ELEGIDA)
    entrega.concretar_adopcion(ficha, lucia)

    alojamiento.refresh_from_db()
    assert alojamiento.motivo_fin == Alojamiento.MotivoFin.ADOPCION
    assert alojamiento.extensiones == 1
    movimientos = MovimientoPuntos.objects.filter(hogar=lucia.perfil_transito)
    assert sum(m.puntos for m in movimientos) == config.PUNTOS_TRANSITO_COMPLETADO
