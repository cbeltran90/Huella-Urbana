from django.contrib import admin
from unfold.admin import ModelAdmin

from apps.cuentas.permisos_admin import es_administrador

from .models import Coincidencia, FichaAnimal


class SoloConsultaDelAdministrador:
    """Lo ve solo el administrador y es de consulta (el moderador usa el panel).

    Las fichas y las coincidencias cambian por sus reglas (cambiar_estado, la fusión, la
    decisión de quien responde): editarlas o borrarlas desde acá se las saltaría.
    """

    def has_module_permission(self, request):
        return es_administrador(request)

    def has_view_permission(self, request, obj=None):
        return es_administrador(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(FichaAnimal)
class FichaAnimalAdmin(SoloConsultaDelAdministrador, ModelAdmin):
    list_display = ("__str__", "especie", "estado", "responsable", "cuidador", "es_privada")
    list_filter = ("estado", "especie", "es_privada")
    search_fields = ("nombre", "chip")


@admin.register(Coincidencia)
class CoincidenciaAdmin(SoloConsultaDelAdministrador, ModelAdmin):
    list_display = (
        "publicacion",
        "ficha",
        "atributos_coincidentes",
        "similitud_visual",
        "elegida_por_autor",
        "decision_responsable",
    )
    list_filter = ("decision_responsable", "elegida_por_autor")
    raw_id_fields = ("publicacion", "ficha")
