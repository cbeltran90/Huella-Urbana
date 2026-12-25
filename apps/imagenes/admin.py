from django.contrib import admin
from django.core.files.storage import default_storage
from django.urls import reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from apps.cuentas.permisos_admin import es_administrador

from .models import Fotografia


def _direccion(fotografia):
    """Las fotos de denuncias se piden a la vista con permisos; las demás, a /media/."""
    if fotografia.denuncia_id:
        return reverse("imagenes:privada", args=[fotografia.pk])
    return default_storage.url(fotografia.archivo)


class RevisionFilter(admin.SimpleListFilter):
    title = "revisión"
    parameter_name = "revision"

    def lookups(self, request, model_admin):
        return [("pendientes", "Pendientes de revisión"), ("revisadas", "Ya revisadas")]

    def queryset(self, request, queryset):
        if self.value() == "pendientes":
            return queryset.exclude(motivo_revision="")
        if self.value() == "revisadas":
            return queryset.filter(revisada_por__isnull=False)
        return queryset


@admin.register(Fotografia)
class FotografiaAdmin(ModelAdmin):
    """Fotografías, para que el administrador las consulte.

    La revisión de las fotos marcadas (aprobar, quitar la foto o eliminar la publicación) se
    hace en "Imágenes para revisar", dentro del panel de moderación (apps.imagenes.views).
    """

    list_display = (
        "id",
        "vista_previa",
        "ficha",
        "tiene_animal",
        "motivo_revision",
        "subida_por",
        "revisada_por",
    )
    list_filter = (RevisionFilter, "motivo_revision", "tiene_animal")
    readonly_fields = ("archivo", "hash_sha256", "hash_perceptual")

    @admin.display(description="Foto")
    def vista_previa(self, fotografia):
        if not fotografia.archivo:
            return "—"
        return format_html(
            '<img src="{}" alt="" style="height:64px;border-radius:4px">',
            _direccion(fotografia),
        )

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
