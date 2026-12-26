from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import ContenidoInformativo


@admin.register(ContenidoInformativo)
class ContenidoInformativoAdmin(ModelAdmin):
    list_display = (
        "titulo",
        "tipo",
        "categoria",
        "organismo_emisor",
        "fecha_publicacion",
        "vigencia_hasta",
    )
    list_filter = ("tipo", "categoria")
    search_fields = ("titulo", "organismo_emisor")
    raw_id_fields = ("autor",)
    date_hierarchy = "fecha_publicacion"
