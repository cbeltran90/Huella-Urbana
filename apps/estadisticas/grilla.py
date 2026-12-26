"""Grilla de celdas de unos 500 metros sobre Ushuaia, para la distribución por sector."""

import math
import re

from apps.cuentas import geo

LADO_METROS = 500
_METROS_POR_GRADO = 111_320
_LATITUD_MEDIA = math.radians((geo.LATITUD_MIN + geo.LATITUD_MAX) / 2)

ALTO = LADO_METROS / _METROS_POR_GRADO
ANCHO = LADO_METROS / (_METROS_POR_GRADO * math.cos(_LATITUD_MEDIA))
FILAS = math.ceil((geo.LATITUD_MAX - geo.LATITUD_MIN) / ALTO)
COLUMNAS = math.ceil((geo.LONGITUD_MAX - geo.LONGITUD_MIN) / ANCHO)


def codigo_de(lon, lat):
    """El código "fila-columna" de la celda del punto; empieza en 0-0, al sudoeste."""
    fila = math.floor((lat - geo.LATITUD_MIN) / ALTO)
    columna = math.floor((lon - geo.LONGITUD_MIN) / ANCHO)
    return f"{fila}-{columna}"


def limites(codigo):
    """Las esquinas ((sur, oeste), (norte, este)) de la celda, o None si el código no existe."""
    partes = re.fullmatch(r"([0-9]{1,3})-([0-9]{1,3})", codigo)
    if partes is None:
        return None
    fila, columna = (int(parte) for parte in partes.groups())
    if fila >= FILAS or columna >= COLUMNAS:
        return None
    sur = geo.LATITUD_MIN + fila * ALTO
    oeste = geo.LONGITUD_MIN + columna * ANCHO
    return (sur, oeste), (sur + ALTO, oeste + ANCHO)


NIVELES = 4


def nivel(total, maximo):
    """De 1 a NIVELES, según qué parte representa del sector con más publicaciones."""
    return math.ceil(total * NIVELES / maximo)


def niveles(maximo):
    """Qué cantidades abarca cada nivel, para la referencia del mapa. Los vacíos no van."""
    rangos = [
        {
            "nivel": numero,
            "desde": maximo * (numero - 1) // NIVELES + 1,
            "hasta": maximo * numero // NIVELES,
        }
        for numero in range(1, NIVELES + 1)
    ]
    return [rango for rango in rangos if rango["desde"] <= rango["hasta"]]
