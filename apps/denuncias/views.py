"""Denunciar maltrato y ver la denuncia con los canales del CAV."""

from django.contrib.gis.geos import Point
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from apps.cuentas.decoradores import cuenta_habilitada
from apps.imagenes.procesamiento import ImagenInvalida

from . import servicios
from .forms import DenunciaForm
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


@cuenta_habilitada
def detalle(request, pk):
    """La denuncia con el mensaje preparado y los canales del CAV. Solo autor y moderadores."""
    denuncia = get_object_or_404(DenunciaMaltrato, pk=pk)
    if not servicios.puede_ver(request.user, denuncia):
        raise Http404
    contexto = {
        "denuncia": denuncia,
        "fotos": denuncia.fotografias.all(),
        "es_autor": denuncia.usuario_id == request.user.pk,
        "texto_cav": servicios.texto_para_el_cav(denuncia),
    }
    return render(request, "denuncias/detalle.html", contexto)
