from django.contrib import admin
from unfold.admin import ModelAdmin

from apps.cuentas.permisos_admin import es_moderador_o_administrador

from .models import ReporteModeracion


@admin.register(ReporteModeracion)
class ReporteModeracionAdmin(ModelAdmin):
    """Reportes de publicaciones: los ven el moderador y el administrador."""

    list_display = ("id", "publicacion", "motivo", "estado", "reportante", "fecha")
    list_filter = ("estado", "motivo")
    search_fields = ("comentario", "reportante__nombre_usuario")

    def has_module_permission(self, request):
        return es_moderador_o_administrador(request)

    def has_view_permission(self, request, obj=None):
        return es_moderador_o_administrador(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
