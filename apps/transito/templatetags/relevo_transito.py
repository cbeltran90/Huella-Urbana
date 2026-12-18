from django import template

from apps.transito import relevo

register = template.Library()


@register.inclusion_tag("transito/_buscar_relevo.html", takes_context=True)
def buscar_relevo(context, ficha):
    """En la ficha: el botón para el hogar que la tiene, y el aviso al volver."""
    request = context["request"]
    return {
        "ficha": ficha,
        "puede": relevo.puede_buscar_relevo(request.user, ficha),
        "buscado": request.GET.get("relevo") == "1",
    }
