"""Consulta de los hogares de tránsito, sus alojamientos y las postulaciones para el panel
de moderación."""

from django.db.models import Count, Q

from apps.cuentas.models import EstadoCuenta
from apps.fichas.models import FichaAnimal

from .models import Alojamiento, PerfilTransito, Postulacion

LIMITE_RESULTADOS = 50
CON_ROL = "con_rol"
SIN_ROL = "sin_rol"
ABIERTOS = "abiertos"
CERRADOS = "cerrados"


def buscar_hogares(texto="", *, estado=""):
    """Perfiles de tránsito que coinciden con los filtros, con cuántos animales alojan hoy.

    "texto" busca en el correo y en el nombre de usuario. "estado" es CON_ROL (perfil activo)
    o SIN_ROL (perfil desactivado por la persona o por un moderador). No lista los de cuentas
    eliminadas, que quedan vacíos.
    """
    hogares = (
        PerfilTransito.objects.exclude(usuario__estado_cuenta=EstadoCuenta.ELIMINADA)
        .select_related("usuario")
        .annotate(
            alojados=Count("alojamientos", filter=Q(alojamientos__fecha_fin_real__isnull=True))
        )
    )
    texto = (texto or "").strip()
    if texto:
        hogares = hogares.filter(
            Q(usuario__email__icontains=texto) | Q(usuario__nombre_usuario__icontains=texto)
        )
    if estado == CON_ROL:
        hogares = hogares.filter(activo=True)
    elif estado == SIN_ROL:
        hogares = hogares.filter(activo=False)
    return hogares.order_by("usuario__nombre_usuario", "pk")


def alojamientos_abiertos(perfil):
    """Los animales que el hogar tiene hoy, del ingreso más reciente al más viejo."""
    return (
        Alojamiento.objects.filter(hogar=perfil, fecha_fin_real__isnull=True)
        .select_related("ficha")
        .order_by("-fecha_ingreso", "-pk")
    )


def buscar_alojamientos(texto="", *, estado="", motivo=""):
    """Alojamientos que coinciden con los filtros, del ingreso más reciente al más viejo.

    "texto" busca en el nombre del animal y en el correo o nombre de usuario del hogar.
    "estado" es ABIERTOS (el animal sigue en el hogar) o CERRADOS. "motivo" es uno de
    Alojamiento.MotivoFin y deja solo los cerrados por ese motivo.
    """
    alojamientos = Alojamiento.objects.select_related("ficha", "hogar__usuario")
    texto = (texto or "").strip()
    if texto:
        alojamientos = alojamientos.filter(
            Q(ficha__nombre__icontains=texto)
            | Q(hogar__usuario__email__icontains=texto)
            | Q(hogar__usuario__nombre_usuario__icontains=texto)
        )
    if estado == ABIERTOS:
        alojamientos = alojamientos.filter(fecha_fin_real__isnull=True)
    elif estado == CERRADOS:
        alojamientos = alojamientos.filter(fecha_fin_real__isnull=False)
    if motivo:
        alojamientos = alojamientos.filter(motivo_fin=motivo)
    return alojamientos.order_by("-fecha_ingreso", "-pk")


def buscar_postulaciones(texto="", *, tipo="", estado=""):
    """Postulaciones que coinciden con los filtros, de la más nueva a la más vieja.

    "texto" busca en el nombre del animal y en el correo o nombre de usuario de quien se
    postuló. "tipo" y "estado" son valores de Postulacion.Tipo y Postulacion.Estado.
    """
    postulaciones = Postulacion.objects.select_related("ficha", "usuario")
    texto = (texto or "").strip()
    if texto:
        postulaciones = postulaciones.filter(
            Q(ficha__nombre__icontains=texto)
            | Q(usuario__email__icontains=texto)
            | Q(usuario__nombre_usuario__icontains=texto)
        )
    if tipo:
        postulaciones = postulaciones.filter(tipo=tipo)
    if estado:
        postulaciones = postulaciones.filter(estado=estado)
    return postulaciones.order_by("-fecha", "-pk")


def especies_legibles(perfil):
    """Las especies que acepta el hogar, con su nombre: "Perro, Gato"."""
    nombres = dict(FichaAnimal.Especie.choices)
    return ", ".join(nombres.get(especie, especie) for especie in perfil.especies)
