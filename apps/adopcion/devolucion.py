"""El adoptante devuelve un animal adoptado: la ficha vuelve a "en adopción" (CU-31)."""

from django.contrib.gis.geos import Point
from django.db import transaction

from apps.cuentas import geo
from apps.cuentas.models import EstadoCuenta
from apps.cuentas.servicios import esta_suspendido
from apps.fichas.models import FichaAnimal
from apps.fichas.permisos import es_responsable
from apps.fichas.servicios import cambiar_estado
from apps.notificaciones.models import Notificacion
from apps.notificaciones.servicios import notificar
from apps.publicaciones import avisos, ubicacion
from apps.publicaciones import servicios as publicaciones
from apps.transito.ingreso import alojar_en_hogar
from apps.transito.models import Alojamiento
from apps.transito.servicios import es_hogar_de_transito

from .models import Devolucion

MOTIVO_MAXIMO = 500  # largo de Devolucion.motivo
CONTACTO_MAXIMO = 100  # largo de FichaAnimal.cuidador_contacto

MENSAJE_NO_PUEDE = "Solo quien adoptó a la mascota puede devolverla."
MENSAJE_FALTA_MOTIVO = "Contanos el motivo de la devolución."
MENSAJE_MOTIVO_LARGO = f"El motivo no puede superar los {MOTIVO_MAXIMO} caracteres."
MENSAJE_FALTA_CONTACTO = "Indicá quién tiene ahora a la mascota y un teléfono."
MENSAJE_CONTACTO_LARGO = f"El contacto no puede superar los {CONTACTO_MAXIMO} caracteres."
MENSAJE_FALTA_PUNTO = "Marcá en el mapa dónde está la mascota."
MENSAJE_FUERA_DE_ZONA = "El punto tiene que estar en Ushuaia y alrededores."


class DevolucionNoPermitida(ValueError):
    """No se puede registrar la devolución; el mensaje se puede mostrar."""


class UbicacionInvalida(ValueError):
    """Falta el punto o está fuera de la zona; el mensaje se puede mostrar."""


def adopcion_vigente(ficha):
    """La adopción de la ficha que no se devolvió, o None."""
    return (
        ficha.adopciones.filter(devolucion__isnull=True)
        .select_related("adoptante", "entregado_por")
        .first()
    )


def ultima_devolucion(ficha):
    """La devolución más reciente de la ficha, o None."""
    return Devolucion.objects.filter(adopcion__ficha=ficha).first()


def puede_devolver(usuario, ficha):
    """El adoptante: responsable de una ficha registrada con una adopción sin devolver."""
    if not es_responsable(usuario, ficha) or ficha.estado != FichaAnimal.Estado.REGISTRADO:
        return False
    adopcion = adopcion_vigente(ficha)
    return adopcion is not None and adopcion.adoptante_id == usuario.pk


def _la_entrego_como_hogar(ficha, usuario):
    """True si la mascota vivía en su hogar de tránsito cuando la adoptaron."""
    return Alojamiento.objects.filter(
        ficha=ficha, hogar__usuario=usuario, motivo_fin=Alojamiento.MotivoFin.ADOPCION
    ).exists()


def quien_la_recibe(ficha):
    """El usuario que entregó la mascota, si puede volver a tenerla; si no, None.

    No puede si su cuenta no está activa o está suspendida, ni si la entregó como hogar de
    tránsito y ya no lo es.
    """
    adopcion = adopcion_vigente(ficha)
    usuario = adopcion.entregado_por if adopcion else None
    if usuario is None or usuario.estado_cuenta != EstadoCuenta.ACTIVA or esta_suspendido(usuario):
        return None
    if _la_entrego_como_hogar(ficha, usuario) and not es_hogar_de_transito(usuario):
        return None
    return usuario


def necesita_punto(adoptante, receptor):
    """True si ni quien la recibe ni el adoptante tienen domicilio: hay que marcar el punto."""
    return all(
        usuario is None or ubicacion.punto_de_domicilio(usuario) is None
        for usuario in (receptor, adoptante)
    )


def _punto_para_publicar(adoptante, receptor, punto):
    """El punto del que sale la ubicación aproximada, o None si se usa el domicilio del receptor."""
    if receptor is not None and ubicacion.punto_de_domicilio(receptor) is not None:
        return None
    propio = ubicacion.punto_de_domicilio(adoptante)
    if propio is not None:
        return propio
    if not isinstance(punto, Point) or punto.empty:
        raise UbicacionInvalida(MENSAJE_FALTA_PUNTO)
    if not geo.en_zona(punto.x, punto.y):
        raise UbicacionInvalida(MENSAJE_FUERA_DE_ZONA)
    return punto


def _validar_texto(texto, maximo, mensaje_falta, mensaje_largo):
    texto = (texto or "").strip()
    if not texto:
        raise DevolucionNoPermitida(mensaje_falta)
    if len(texto) > maximo:
        raise DevolucionNoPermitida(mensaje_largo)
    return texto


@transaction.atomic
def registrar_devolucion(ficha, actor, motivo, *, contacto="", punto=None):
    """El adoptante deja de ser el responsable y la ficha se publica otra vez en adopción.

    - La mascota queda a cargo de quien se la entregó. Si la entregó un hogar de tránsito, se
      registra un nuevo alojamiento, aunque supere su cupo.
    - 'contacto' (nombre y teléfono) va si quedó con otra persona, fuera de la app. Es
      obligatorio si quien la entregó no puede recibirla.
    - La publicación usa la zona de quien la recibe o, si no tiene domicilio, la del adoptante.
      'punto' solo hace falta si 'necesita_punto'.
    Avisa a quien la recibe, a los hogares compatibles y a quienes buscan un animal así. Lanza
    DevolucionNoPermitida o UbicacionInvalida; en ese caso no cambia nada. Devuelve la Devolucion.
    """
    actual = FichaAnimal.objects.select_for_update().get(pk=ficha.pk)
    if not puede_devolver(actor, actual):
        raise DevolucionNoPermitida(MENSAJE_NO_PUEDE)
    motivo = _validar_texto(motivo, MOTIVO_MAXIMO, MENSAJE_FALTA_MOTIVO, MENSAJE_MOTIVO_LARGO)
    receptor = None if (contacto or "").strip() else quien_la_recibe(actual)
    if receptor is None:
        contacto = _validar_texto(
            contacto, CONTACTO_MAXIMO, MENSAJE_FALTA_CONTACTO, MENSAJE_CONTACTO_LARGO
        )
    punto = _punto_para_publicar(actor, receptor, punto)

    vuelve_al_hogar = receptor is not None and _la_entrego_como_hogar(actual, receptor)
    devolucion = Devolucion.objects.create(adopcion=adopcion_vigente(actual), motivo=motivo)
    cambiar_estado(
        actual,
        FichaAnimal.Estado.EN_ADOPCION,
        actor=actor,
        cambios={
            "responsable": None,
            "cuidador": receptor,
            "cuidador_contacto": "" if receptor else contacto,
            "es_privada": False,
        },
    )
    if vuelve_al_hogar:
        alojar_en_hogar(
            actual,
            receptor,
            vacunado=actual.vacunado,
            castrado=actual.castrado,
            desparasitado=actual.desparasitado,
        )
    publicaciones.publicar_adopcion_de_ficha(actual, actor, punto=punto)
    avisos.avisar_busquedas(actual)
    if receptor is not None:
        notificar(
            receptor,
            Notificacion.Tipo.SISTEMA,
            f"{actual.nombre or 'La mascota'} vuelve a estar a tu cargo",
            f"Quien la adoptó la devolvió. Motivo: {motivo}",
            ficha=actual,
        )
    ficha.refresh_from_db()
    return devolucion
