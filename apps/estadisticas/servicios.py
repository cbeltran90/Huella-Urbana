"""Indicadores agregados sobre las publicaciones y los reportes (CU-33)."""

from collections import Counter
from dataclasses import dataclass
from datetime import date

from django.db.models import Count

from apps.cuentas.moderacion import puede_moderar
from apps.fichas.models import FichaAnimal
from apps.fichas.permisos import puede_ver
from apps.moderacion.models import ReporteModeracion
from apps.publicaciones import avistamientos
from apps.publicaciones.models import Publicacion

from . import grilla

SIN_ESPECIE = "Sin dato"


@dataclass(frozen=True)
class Periodo:
    """Un rango de fechas, con el primer y el último día incluidos."""

    desde: date
    hasta: date


def puede_consultar(usuario):
    """Las organizaciones (también Zoonosis), los moderadores y los administradores."""
    return puede_moderar(usuario) or (
        usuario.is_authenticated and (usuario.es_organizacion or usuario.es_zoonosis)
    )


def _en_periodo(consulta, periodo):
    return consulta.filter(fecha__date__gte=periodo.desde, fecha__date__lte=periodo.hasta)


def publicaciones(periodo):
    """Las publicaciones hechas en el período, sin las que eliminó moderación."""
    consulta = Publicacion.objects.exclude(estado=Publicacion.Estado.ELIMINADA)
    return _en_periodo(consulta, periodo).order_by()


def _cantidades(consulta, campo):
    """Cuántas filas hay por cada valor del campo."""
    return Counter(dict(consulta.order_by().values_list(campo).annotate(Count("pk"))))


def por_tipo(periodo):
    """Total, vigentes y cerradas de cada tipo. Un avistamiento vencido cuenta como cerrado."""
    todas = publicaciones(periodo)
    totales = _cantidades(todas, "tipo")
    vigentes = _cantidades(
        avistamientos.sin_caducados(todas.filter(estado=Publicacion.Estado.VIGENTE)), "tipo"
    )
    return [
        {
            "clave": clave,
            "nombre": nombre,
            "total": totales[clave],
            "vigentes": vigentes[clave],
            "cerradas": totales[clave] - vigentes[clave],
        }
        for clave, nombre in Publicacion.Tipo.choices
    ]


def por_especie(periodo):
    """Cuántas hay de cada especie. La fauna silvestre no entra: no lleva especie."""
    totales = _cantidades(
        publicaciones(periodo).exclude(tipo=Publicacion.Tipo.SILVESTRE), "especie"
    )
    return [
        {"clave": clave, "nombre": nombre, "total": totales[clave]}
        for clave, nombre in [*FichaAnimal.Especie.choices, ("", SIN_ESPECIE)]
    ]


def reportes_por_estado(periodo):
    """Cuántos reportes de publicaciones se hicieron en el período, según su estado."""
    totales = _cantidades(_en_periodo(ReporteModeracion.objects.all(), periodo), "estado")
    return [
        {"clave": clave, "nombre": nombre, "total": totales[clave]}
        for clave, nombre in ReporteModeracion.Estado.choices
    ]


def por_celda(periodo):
    """Cuántas publicaciones hay en cada celda de la grilla, de la que más tiene a la que menos.

    Usa el punto que ya se muestra en el mapa, nunca un domicilio exacto.
    """
    puntos = publicaciones(periodo).values_list("ubicacion", flat=True)
    totales = Counter(grilla.codigo_de(punto.x, punto.y) for punto in puntos)
    return [
        {"codigo": codigo, "total": total, "limites": grilla.limites(codigo)}
        for codigo, total in sorted(totales.items(), key=lambda par: (-par[1], par[0]))
    ]


def fichas(periodo, usuario, *, tipo="", especie="", celda=""):
    """Las fichas de las publicaciones de un indicador, sin repetir.

    Devuelve las que la persona puede ver y cuántas quedan afuera por ser privadas.
    """
    consulta = publicaciones(periodo).filter(ficha__isnull=False)
    if tipo:
        consulta = consulta.filter(tipo=tipo)
    if especie:
        consulta = consulta.filter(especie=especie)
    pares = consulta.values_list("ficha", "ubicacion")
    ids = {pk for pk, punto in pares if not celda or grilla.codigo_de(punto.x, punto.y) == celda}
    todas = FichaAnimal.objects.filter(pk__in=ids)
    visibles = [ficha for ficha in todas if puede_ver(usuario, ficha)]
    return visibles, len(ids) - len(visibles)
