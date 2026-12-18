from django import template

from apps.denuncias import canales

register = template.Library()


@register.inclusion_tag("denuncias/_canales_cav.html", takes_context=True)
def canales_cav(context, texto, url_enviado=None):
    """Los canales del CAV con el mensaje preparado.

    Con "url_enviado", agrega el botón «Ya lo envié», que hace POST a esa dirección: quien usa
    el componente guarda la marca. El componente no guarda nada.
    """
    return {
        "texto": texto,
        "whatsapp": canales.enlace_whatsapp(texto),
        "formulario": canales.enlace_formulario(),
        "url_enviado": url_enviado,
        "csrf_token": context.get("csrf_token"),
    }
