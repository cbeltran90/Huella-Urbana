from django import template

from apps.denuncias import canales

register = template.Library()


@register.inclusion_tag("denuncias/_canales_cav.html", takes_context=True)
def canales_cav(context, texto, url_enviado=None, url_canal=None):
    """Los canales del CAV con el mensaje preparado.

    Con "url_enviado", agrega el botón «Ya lo envié», que hace POST a esa dirección: quien usa
    el componente guarda la marca. Con "url_canal", los botones de WhatsApp y del formulario
    hacen POST a esa dirección (campo "canal") en una pestaña nueva, para que se guarde el
    canal elegido antes de abrirlo. El componente no guarda nada.
    """
    return {
        "texto": texto,
        "whatsapp": canales.enlace_whatsapp(texto),
        "formulario": canales.enlace_formulario(),
        "url_enviado": url_enviado,
        "url_canal": url_canal,
        "csrf_token": context.get("csrf_token"),
    }
