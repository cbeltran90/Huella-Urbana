from django import template

from apps.adopcion import devolucion
from apps.fichas.permisos import decide_por_la_ficha, es_moderador

register = template.Library()


@register.inclusion_tag("adopcion/_boton_devolver.html", takes_context=True)
def boton_devolver(context, ficha):
    """En la ficha: el botón para que el adoptante la devuelva (CU-31)."""
    return {
        "ficha": ficha,
        "puede": devolucion.puede_devolver(context["request"].user, ficha),
    }


@register.inclusion_tag("adopcion/_devolucion.html", takes_context=True)
def datos_de_devolucion(context, ficha):
    """En la ficha: por qué la devolvieron, para quien la tiene a cargo (CU-31).

    Si la tiene alguien sin cuenta, el moderador ve además cómo comunicarse con esa persona.
    """
    request = context["request"]
    ultima = devolucion.ultima_devolucion(ficha)
    return {
        "devuelta": request.GET.get("devuelta") == "1" and ultima is not None,
        "ficha": ficha,
        "devolucion": ultima if decide_por_la_ficha(request.user, ficha) else None,
        "contacto": ficha.cuidador_contacto if es_moderador(request.user) else "",
    }
