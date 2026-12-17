from django import template

from apps.transito import hitos
from apps.transito.models import HitoSanitario

register = template.Library()

MENSAJE_SIN_PUNTOS = (
    "Se actualizó la ficha. Este hito no suma puntos porque ya estaba cumplido al llegar "
    "al hogar o ya se había registrado."
)


def _aviso(valor):
    """El aviso después de registrar un hito, según los puntos que vienen en la URL."""
    if valor is None or not valor.isdigit():
        return None
    puntos = int(valor)
    if puntos == 0:
        return MENSAJE_SIN_PUNTOS
    return f"Registraste el hito y sumaste {puntos} puntos."


@register.inclusion_tag("transito/_hitos.html", takes_context=True)
def hitos_sanitarios(context, ficha):
    """En la ficha: los hitos sanitarios, solo para el hogar que tiene hoy a la mascota."""
    request = context["request"]
    if not hitos.puede_registrar_hito(request.user, ficha):
        return {"mostrar": False}
    registrados = list(ficha.hitos_sanitarios.all())
    hechos = {hito.tipo for hito in registrados}
    return {
        "mostrar": True,
        "ficha": ficha,
        "registrados": registrados,
        "pendientes": [
            (valor, etiqueta)
            for valor, etiqueta in HitoSanitario.Tipo.choices
            if valor not in hechos
        ],
        "csrf_token": context.get("csrf_token"),
        "aviso": _aviso(request.GET.get("hito")),
    }
