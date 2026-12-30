"""Lo pendiente de moderación, para la portada del panel."""

from django.urls import reverse


def contadores():
    """Cuánto hay pendiente en cada sección, con su dirección.

    Cada elemento es un dict con "titulo", "cantidad" y "url". Los modelos se importan acá
    para que el panel no dependa de cómo se cargan las demás apps.
    """
    from apps.cuentas.models import Sancion
    from apps.cuentas.moderacion import fichas_de_cuentas_suspendidas
    from apps.imagenes.moderacion import pendientes as imagenes_pendientes
    from apps.moderacion.models import ReporteModeracion, SugerenciaFusion
    from apps.publicaciones import avistamientos
    from apps.publicaciones.models import Publicacion

    return [
        {
            "titulo": "Reportes pendientes",
            "cantidad": ReporteModeracion.objects.filter(
                estado=ReporteModeracion.Estado.PENDIENTE
            ).count(),
            "url": reverse("panel:reportes"),
        },
        {
            "titulo": "Fusiones sugeridas",
            "cantidad": SugerenciaFusion.objects.filter(
                estado=SugerenciaFusion.Estado.PENDIENTE
            ).count(),
            "url": reverse("panel:fusiones"),
        },
        {
            "titulo": "Imágenes para revisar",
            "cantidad": imagenes_pendientes().count(),
            "url": reverse("panel:imagenes"),
        },
        {
            "titulo": "Sanciones vigentes",
            "cantidad": Sancion.objects.vigentes().count(),
            "url": reverse("panel:sanciones"),
        },
        {
            "titulo": "Fichas de cuentas suspendidas",
            "cantidad": fichas_de_cuentas_suspendidas().count(),
            "url": reverse("panel:fichas_suspendidas"),
        },
        {
            "titulo": "Avistamientos de fauna silvestre",
            # Los vencidos cuentan como cerrados, igual que en las estadísticas.
            "cantidad": avistamientos.sin_caducados(
                Publicacion.objects.filter(
                    tipo=Publicacion.Tipo.SILVESTRE, estado=Publicacion.Estado.VIGENTE
                )
            ).count(),
            "url": reverse("panel:silvestres"),
        },
    ]
