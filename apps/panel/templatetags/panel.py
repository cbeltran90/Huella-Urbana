from django import template

from apps.panel import menu

register = template.Library()


@register.inclusion_tag("panel/_menu.html", takes_context=True)
def menu_panel(context):
    """El menú lateral del panel, con la sección actual marcada."""
    return {"entradas": menu.entradas(context["request"].path)}
