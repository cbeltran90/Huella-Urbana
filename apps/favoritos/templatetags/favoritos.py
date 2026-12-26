from django import template

from apps.favoritos import servicios

register = template.Library()


@register.inclusion_tag("favoritos/_aviso.html", takes_context=True)
def aviso_de_favorita(context, ficha):
    """En la ficha, al volver de marcarla: confirma, o explica por qué no se pudo (CU-22)."""
    request = context["request"]
    resultado = request.GET.get("favorita")
    marcada = servicios.es_favorita(request.user, ficha)
    return {
        "marcada": resultado == "1" and marcada,
        "error": servicios.MENSAJE_NO_PUEDE if resultado == "0" and not marcada else "",
    }


@register.inclusion_tag("favoritos/_boton.html", takes_context=True)
def boton_favorita(context, ficha):
    """En la ficha: marcarla como favorita o quitarla (CU-22)."""
    usuario = context["request"].user
    marcada = servicios.es_favorita(usuario, ficha)
    return {
        "ficha": ficha,
        "marcada": marcada,
        "puede_marcar": not marcada and servicios.puede_marcar(usuario, ficha),
        "csrf_token": context.get("csrf_token"),
    }
