"""Secciones del menú del panel de moderación.

Una línea por sección: (título, nombre de la URL). Para sumar una sección nueva alcanza con
agregar su línea; el orden de la lista es el del menú. Las últimas llevan a páginas de otras
apps que los moderadores administran o consultan: se abren fuera del panel.
"""

from django.urls import reverse

SECCIONES = [
    ("Inicio", "panel:inicio"),
    ("Reportes", "panel:reportes"),
    ("Publicaciones", "panel:publicaciones"),
    ("Fusiones de fichas", "panel:fusiones"),
    ("Imágenes para revisar", "panel:imagenes"),
    ("Usuarios", "panel:usuarios"),
    ("Sanciones", "panel:sanciones"),
    ("Fichas de cuentas suspendidas", "panel:fichas_suspendidas"),
    ("Hogares de tránsito", "panel:hogares"),
    ("Alojamientos", "panel:alojamientos"),
    ("Postulaciones", "panel:postulaciones"),
    ("Fauna silvestre", "panel:silvestres"),
    ("Denuncias", "panel:denuncias"),
    ("Comederos y bebederos", "panel:comederos"),
    ("Directorio de contactos", "contenidos:contactos"),
    ("Novedades y alertas", "contenidos:novedades"),
    ("Estadísticas", "estadisticas:inicio"),
]


def entradas(ruta_actual):
    """Las secciones con su dirección y si es la que se está viendo.

    Una sección está activa si la página actual es la suya o una de sus páginas internas
    (por ejemplo, un reporte dentro de "Reportes"). El inicio, solo si es exactamente él.
    """
    inicio = reverse("panel:inicio")
    lista = []
    for titulo, nombre_url in SECCIONES:
        url = reverse(nombre_url)
        activa = ruta_actual == url if url == inicio else ruta_actual.startswith(url)
        lista.append({"titulo": titulo, "url": url, "activa": activa})
    return lista
