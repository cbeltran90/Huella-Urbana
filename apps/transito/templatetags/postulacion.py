from django import template

from apps.cuentas.servicios import esta_suspendido
from apps.fichas.models import FichaAnimal
from apps.fichas.permisos import es_moderador
from apps.transito import eleccion, postulaciones
from apps.transito.models import Postulacion

register = template.Library()

# Los demás motivos esconden el botón sin decir nada (por ejemplo, quien tiene el animal).
MOTIVOS_QUE_SE_MUESTRAN = ("suspendido", "en_pausa", "ya_hay_hogar", "ya_hay_adoptante")


@register.inclusion_tag("transito/_postulacion.html", takes_context=True)
def postulacion_de_transito(context, ficha):
    """En la ficha: postularse, ver la postulación o retirarla.

    Solo lo ven los hogares de tránsito, y solo en una ficha en adopción. Un visitante, una
    persona sin perfil de tránsito o quien tiene el animal a su cargo no ven nada.

    Solo muestra la postulación propia de tipo tránsito: la de adopción es de otro panel.
    """
    request = context["request"]
    usuario = request.user
    vacio = {"mostrar": False}
    if not usuario.is_authenticated or ficha.estado != FichaAnimal.Estado.EN_ADOPCION:
        return vacio
    contexto = {
        "mostrar": True,
        "ficha": ficha,
        "csrf_token": context.get("csrf_token"),
        "postulado": request.GET.get("postulado") == "1",
    }
    propia = Postulacion.objects.filter(
        ficha=ficha,
        usuario=usuario,
        tipo=Postulacion.Tipo.TRANSITO,
        estado__in=postulaciones.ESTADOS_ACTIVOS,
    ).first()
    if propia is not None:
        return {**contexto, "propia": propia}
    motivo = postulaciones.motivo_para_no_postularse(usuario, ficha)
    if motivo is None:
        return {**contexto, "puede": True}
    codigo, mensaje = motivo
    if codigo not in MOTIVOS_QUE_SE_MUESTRAN:
        return vacio
    return {**contexto, "motivo": mensaje, "en_pausa": codigo == "en_pausa"}


@register.inclusion_tag("transito/_elegir_hogar.html", takes_context=True)
def elegir_hogar_de_transito(context, ficha):
    """En la ficha: para quien puede elegir, el acceso a los postulantes o el hogar elegido.

    Elige quien tiene la mascota a su cargo (ver eleccion.puede_elegir). Los moderadores, que
    no eligen si hay alguien a cargo, ven igual el hogar elegido para poder registrar el ingreso
    o cancelar la entrega. Los datos de cada postulante (contacto, advertencias) están en la
    pantalla de elegir; acá solo se ve cuántos hay o, si ya se eligió, el hogar elegido con su
    contacto. Una cuenta suspendida no ve nada.
    """
    request = context["request"]
    usuario = request.user
    if not usuario.is_authenticated or esta_suspendido(usuario):
        return {"mostrar": False}
    puede = eleccion.puede_elegir(usuario, ficha)
    modera = es_moderador(usuario) and ficha.estado == FichaAnimal.Estado.EN_ADOPCION
    if not (puede or modera):
        return {"mostrar": False}
    elegida = (
        Postulacion.objects.filter(
            ficha=ficha, tipo=Postulacion.Tipo.TRANSITO, estado=Postulacion.Estado.ELEGIDA
        )
        .select_related("usuario")
        .first()
    )
    return {
        "mostrar": True,
        "ficha": ficha,
        "elegida": elegida,
        "cantidad": len(eleccion.postulantes_habilitados(ficha)) if puede and not elegida else 0,
        "elegido": request.GET.get("elegido") == "1",
        # Con un adoptante elegido se ve cuántos hay, pero no se puede elegir.
        "hay_adoptante": puede and not elegida and eleccion.hay_adoptante_elegido(ficha),
        "mensaje_adoptante": eleccion.MENSAJE_YA_HAY_ADOPTANTE,
    }
