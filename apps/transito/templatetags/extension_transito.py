from django import template

from apps.transito import extension
from apps.transito.relevo import alojamiento_abierto

register = template.Library()


@register.inclusion_tag("transito/_extender_plazo.html", takes_context=True)
def extender_plazo(context, ficha):
    """En la ficha: el botón para el hogar a cargo y, al volver, la nueva fecha de fin."""
    request = context["request"]
    puede = extension.puede_extender(request.user, ficha)
    extendido = request.GET.get("extendido") == "1"
    alojamiento = alojamiento_abierto(ficha) if (puede or extendido) else None
    return {
        "ficha": ficha,
        "puede": puede,
        "extendido": extendido and alojamiento is not None,
        "fin": alojamiento.fecha_fin_prevista if alojamiento else None,
    }
