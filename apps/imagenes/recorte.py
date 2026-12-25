"""El recorte cuadrado que elige el usuario al subir una foto (para la miniatura).

Llega del navegador como "x,y,lado": proporciones entre 0 y 1 de la foto tal como se ve
(ya rotada). "x" es el borde izquierdo sobre el ancho, "y" el borde superior sobre el alto y
"lado" el lado del cuadrado sobre el ancho. Si falta o no se entiende, la miniatura se recorta
al centro: nunca es un error para quien publica.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Recorte:
    x: float
    y: float
    lado: float


def leer(texto):
    """Un Recorte, o None si el texto no es un recorte válido."""
    try:
        x, y, lado = (float(parte) for parte in str(texto).split(","))
    except (TypeError, ValueError):
        return None
    # Las comparaciones descartan también "nan" e "inf".
    if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < lado <= 1):
        return None
    return Recorte(x, y, lado)


def caja(recorte, ancho, alto):
    """(izquierda, arriba, derecha, abajo) en píxeles: cuadrada y siempre dentro de la foto."""
    lado = max(1, min(round(recorte.lado * ancho), ancho, alto))
    izquierda = min(max(round(recorte.x * ancho), 0), ancho - lado)
    arriba = min(max(round(recorte.y * alto), 0), alto - lado)
    return (izquierda, arriba, izquierda + lado, arriba + lado)


# Más que suficiente para MAX_FOTOS; lo que sobre se ignora.
MAX_RECORTES = 10


def leer_varios(texto):
    """Uno por foto, separados por ";" y en el orden de las fotos. Sin texto: lista vacía."""
    if not texto:
        return []
    return [leer(parte) for parte in str(texto).split(";")[:MAX_RECORTES]]


def de_la_foto(recortes, indice):
    """El recorte de la foto número "indice" (desde 0), o None si no vino."""
    return recortes[indice] if indice < len(recortes) else None
