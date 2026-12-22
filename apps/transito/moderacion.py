"""Consulta de los hogares de tránsito para el panel de moderación."""

from django.db.models import Count, Q

from apps.cuentas.models import EstadoCuenta
from apps.fichas.models import FichaAnimal

from .models import Alojamiento, PerfilTransito

LIMITE_RESULTADOS = 50
CON_ROL = "con_rol"
SIN_ROL = "sin_rol"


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


def especies_legibles(perfil):
    """Las especies que acepta el hogar, con su nombre: "Perro, Gato"."""
    nombres = dict(FichaAnimal.Especie.choices)
    return ", ".join(nombres.get(especie, especie) for especie in perfil.especies)
