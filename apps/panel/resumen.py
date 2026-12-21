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
    from apps.publicaciones.models import Publicacion

    return [
        {
            "titulo": "Reportes pendientes",
            "cantidad": ReporteModeracion.objects.filter(
                estado=ReporteModeracion.Estado.PENDIENTE
            ).count(),
            "url": reverse("moderacion:cola"),
        },
        {
            "titulo": "Fusiones sugeridas",
            "cantidad": SugerenciaFusion.objects.filter(
                estado=SugerenciaFusion.Estado.PENDIENTE
            ).count(),
            "url": reverse("moderacion:fusiones"),
        },
        {
            "titulo": "Imágenes para revisar",
            "cantidad": imagenes_pendientes().count(),
            "url": reverse("imagenes:revision"),
        },
        {
            "titulo": "Sanciones vigentes",
            "cantidad": Sancion.objects.vigentes().count(),
            "url": reverse("cuentas:moderacion_usuarios"),
        },
        {
            "titulo": "Fichas de cuentas suspendidas",
            "cantidad": fichas_de_cuentas_suspendidas().count(),
            "url": reverse("cuentas:moderacion_fichas"),
        },
        {
            "titulo": "Avistamientos de fauna silvestre",
            "cantidad": Publicacion.objects.filter(
                tipo=Publicacion.Tipo.SILVESTRE, estado=Publicacion.Estado.VIGENTE
            ).count(),
            "url": reverse("publicaciones:silvestres"),
        },
    ]
