"""Historial de denuncias para el panel de moderación."""

from django.db.models import Prefetch

from apps.imagenes.models import Fotografia

from .models import DenunciaMaltrato

LIMITE_RESULTADOS = 50
DECLARADAS = "declaradas"
SIN_DECLARAR = "sin_declarar"
SIN_CANAL = "sin_canal"


def buscar_denuncias(*, desde=None, hasta=None, envio=""):
    """Denuncias que coinciden con los filtros, de la más nueva a la más vieja.

    "desde" y "hasta" son fechas (inclusive) de cuando se hizo la denuncia. "envio" es
    DECLARADAS (el autor declaró haberla enviado al CAV), SIN_DECLARAR o SIN_CANAL (el autor
    no eligió WhatsApp ni el formulario). Cada denuncia trae sus fotos.
    """
    denuncias = DenunciaMaltrato.objects.prefetch_related(
        Prefetch("fotografias", queryset=Fotografia.objects.order_by("pk"))
    )
    if desde:
        denuncias = denuncias.filter(fecha__date__gte=desde)
    if hasta:
        denuncias = denuncias.filter(fecha__date__lte=hasta)
    if envio == DECLARADAS:
        denuncias = denuncias.filter(envio_declarado=True)
    elif envio == SIN_DECLARAR:
        denuncias = denuncias.filter(envio_declarado=False)
    elif envio == SIN_CANAL:
        denuncias = denuncias.filter(canal="")
    return denuncias.order_by("-fecha", "-pk")
