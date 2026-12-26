from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .models import Notificacion
from .preferencias import PreferenciaNoPermitida, guardar_preferencias, preferencias_de


@login_required
def mis_avisos(request):
    """Centro de avisos de quien mira la página (CU-50). Verlos no los marca como leídos."""
    avisos = request.user.notificaciones.select_related("ficha", "publicacion")
    presentes = set(avisos.order_by().values_list("tipo", flat=True).distinct())
    tipos = [(valor, nombre) for valor, nombre in Notificacion.Tipo.choices if valor in presentes]
    tipo = request.GET.get("tipo", "")
    if tipo in presentes:
        avisos = avisos.filter(tipo=tipo)
    contexto = {"avisos": avisos, "tipos": tipos, "tipo": tipo}
    return render(request, "notificaciones/mis_avisos.html", contexto)


@login_required
@require_POST
def abrir(request, pk):
    """Marca el aviso como leído y lleva a su publicación, ficha o contenido (CU-50, paso 5)."""
    aviso = get_object_or_404(request.user.notificaciones, pk=pk)
    if not aviso.leida:
        aviso.leida = True
        aviso.save(update_fields=["leida"])
    if aviso.publicacion_id:
        return redirect("publicaciones:detalle", pk=aviso.publicacion_id)
    if aviso.ficha_id:
        return redirect("fichas:detalle", pk=aviso.ficha_id)
    if aviso.contenido_id:
        return redirect("contenidos:novedad", pk=aviso.contenido_id)
    return redirect("notificaciones:mis_avisos")


@login_required
def preferencias(request):
    """Qué tipos de notificación quiere recibir en sus dispositivos (CU-49, pasos 1 a 3).

    Los tipos sin tildar se desactivan. Las alertas sanitarias y los avisos del sistema no se
    pueden desactivar (3A). Al guardar vuelve al perfil.
    """
    error = None
    if request.method == "POST":
        try:
            guardar_preferencias(request.user, request.POST.getlist("tipos"))
        except PreferenciaNoPermitida as motivo:
            error = str(motivo)
        else:
            return redirect(f"{reverse('cuentas:perfil')}?guardado=1")
    contexto = {
        "preferencias": preferencias_de(request.user),
        "error": error,
        "clave_publica_push": settings.VAPID_PUBLIC_KEY,
    }
    return render(request, "notificaciones/preferencias.html", contexto)
