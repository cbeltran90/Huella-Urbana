"""Denunciar maltrato y ver la denuncia con los canales del CAV."""

from django.contrib.gis.geos import Point
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.cuentas.decoradores import cuenta_habilitada
from apps.imagenes.procesamiento import ImagenInvalida

from . import servicios
from .forms import DenunciaForm, EnvioForm
from .models import DenunciaMaltrato


@cuenta_habilitada
def denunciar(request):
    """Cargar descripción, ubicación y fotos; se guarda como no enviada."""
    if request.method == "POST":
        form = DenunciaForm(request.POST, request.FILES)
        if form.is_valid():
            datos = form.cleaned_data
            punto = Point(datos["longitud"], datos["latitud"], srid=4326)
            try:
                denuncia = servicios.crear_denuncia(
                    request.user,
                    descripcion=datos["descripcion"],
                    punto=punto,
                    archivos=datos["fotos"],
                )
            except ImagenInvalida as error:
                form.add_error("fotos", str(error))
            else:
                return redirect("denuncias:detalle", pk=denuncia.pk)
    else:
        form = DenunciaForm()
    return render(request, "denuncias/denunciar.html", {"form": form})


def _detalle(request, denuncia, form_envio=None):
    es_autor = denuncia.usuario_id == request.user.pk
    if form_envio is None and es_autor:
        form_envio = EnvioForm(initial={"codigo_seguimiento": denuncia.codigo_seguimiento})
    contexto = {
        "denuncia": denuncia,
        "fotos": denuncia.fotografias.all(),
        "es_autor": es_autor,
        "texto_cav": servicios.texto_para_el_cav(denuncia),
        "url_canal": reverse("denuncias:elegir_canal", args=[denuncia.pk]),
        "form_envio": form_envio,
        "hecho": request.GET.get("hecho"),
    }
    return render(request, "denuncias/detalle.html", contexto)


@cuenta_habilitada
def detalle(request, pk):
    """La denuncia con el mensaje preparado y los canales del CAV. Solo autor y moderadores."""
    denuncia = get_object_or_404(DenunciaMaltrato, pk=pk)
    if not servicios.puede_ver(request.user, denuncia):
        raise Http404
    return _detalle(request, denuncia)


@require_POST
@cuenta_habilitada
def elegir_canal(request, pk):
    """El autor elige WhatsApp o el formulario: se guarda el canal y se abre."""
    denuncia = get_object_or_404(DenunciaMaltrato, pk=pk, usuario=request.user)
    destino = servicios.elegir_canal(denuncia, request.POST.get("canal"))
    if destino is None:
        return redirect("denuncias:detalle", pk=denuncia.pk)
    return redirect(destino)


@require_POST
@cuenta_habilitada
def declarar_envio(request, pk):
    """El autor declara que la envió y, si lo tiene, carga o corrige el código."""
    denuncia = get_object_or_404(DenunciaMaltrato, pk=pk, usuario=request.user)
    ya_enviada = denuncia.envio_declarado
    form = EnvioForm(request.POST)
    if not form.is_valid():
        return _detalle(request, denuncia, form_envio=form)
    servicios.declarar_envio(denuncia, form.cleaned_data["codigo_seguimiento"])
    hecho = "codigo" if ya_enviada else "enviada"
    return redirect(f"{reverse('denuncias:detalle', args=[denuncia.pk])}?hecho={hecho}")


@cuenta_habilitada
def mis_denuncias(request):
    """Las denuncias del usuario, de la más nueva a la más vieja."""
    denuncias = DenunciaMaltrato.objects.filter(usuario=request.user).order_by("-fecha")
    return render(request, "denuncias/mis_denuncias.html", {"denuncias": denuncias})
