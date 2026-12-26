from django import template

from apps.contenidos import novedades

register = template.Library()


@register.inclusion_tag("contenidos/_alertas.html")
def alertas_sanitarias():
    """En el encabezado de todas las páginas: las alertas vigentes (CU-37)."""
    return {"alertas": novedades.alertas_vigentes()}
