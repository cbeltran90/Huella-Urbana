from django.contrib.auth.decorators import login_required
from django.contrib.gis.geos import Point
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.core.limites import limite_publicaciones
from apps.cuentas.decoradores import cuenta_habilitada
from apps.cuentas.servicios import DomicilioInvalido
from apps.fichas.fusion import FusionNoPermitida
from apps.fichas.models import Coincidencia, FichaAnimal
from apps.fichas.permisos import es_moderador, puede_editar, puede_ver
from apps.imagenes.procesamiento import ImagenInvalida
from apps.imagenes.recorte import de_la_foto
from apps.panel.acceso import panel_requerido

from . import avistamientos, listados, resolucion, servicios, ubicacion, urgente, vinculacion
from .forms import (
    AltaAdopcionForm,
    EditarPublicacionForm,
    ExtravioForm,
    HallazgoForm,
    PeligrosoForm,
    SilvestreForm,
)
from .models import Publicacion


@cuenta_habilitada
@limite_publicaciones
def publicar_extravio(request):
    tiene_domicilio = ubicacion.punto_de_domicilio(request.user) is not None
    parametros = {"usuario": request.user, "tiene_domicilio": tiene_domicilio}
    if request.method == "POST":
        form = ExtravioForm(request.POST, request.FILES, **parametros)
        if form.is_valid():
            datos = form.cleaned_data
            punto = None
            if datos["latitud"] is not None and datos["longitud"] is not None:
                punto = Point(datos["longitud"], datos["latitud"], srid=4326)
            try:
                publicacion = servicios.publicar_extravio(
                    request.user,
                    ficha=datos["ficha"],
                    animal=form.datos_animal(),
                    estado_aparente=datos["estado_aparente"],
                    descripcion=datos["descripcion"],
                    archivo=datos["foto"],
                    punto=punto,
                    recorte=de_la_foto(datos["recortes"], 0),
                )
            except ImagenInvalida as error:
                form.add_error("foto", str(error))
            except DomicilioInvalido as error:
                form.add_error("latitud", str(error))
            else:
                return _destino(publicacion)
    else:
        form = ExtravioForm(**parametros)
    contexto = {
        "form": form,
        "tiene_domicilio": tiene_domicilio,
        "paso_inicial": form.paso_con_error() if form.is_bound else 1,
    }
    return render(request, "publicaciones/publicar_extravio.html", contexto)


def _ve_las_fotos_marcadas(usuario, publicacion):
    """Quien puede editar la ficha, o el autor de una publicación sin ficha, y los moderadores:
    las fotos que esperan la revisión son de ellos, como en la ficha."""
    if not usuario.is_authenticated:
        return False
    if publicacion.ficha_id is not None:
        return puede_editar(usuario, publicacion.ficha)
    return publicacion.autor_id == usuario.pk or es_moderador(usuario)


def detalle(request, pk):
    # Consulta pública. Los avistamientos de fauna silvestre (no los de animales peligrosos,
    # que son públicos) solo los ven su autor y los
    # moderadores (DER): para el resto no existen.
    publicacion = get_object_or_404(
        Publicacion.objects.exclude(estado=Publicacion.Estado.ELIMINADA).select_related("ficha"),
        pk=pk,
    )
    if publicacion.tipo == Publicacion.Tipo.SILVESTRE and not (
        request.user.is_authenticated
        and (publicacion.autor_id == request.user.pk or es_moderador(request.user))
    ):
        raise Http404
    # La publicación muestra las fotos de su ficha (no tiene fotos propias).
    fotos = (publicacion.ficha or publicacion).fotografias.all()
    if not _ve_las_fotos_marcadas(request.user, publicacion):
        fotos = fotos.filter(motivo_revision="")  # las marcadas esperan la revisión
    contexto = {
        "publicacion": publicacion,
        "fotos": fotos,
        "puede_desvincular": vinculacion.puede_desvincular(publicacion, request.user),
        "puede_urgente": urgente.puede_marcar(request.user, publicacion),
        "punto": {"lat": publicacion.ubicacion.y, "lng": publicacion.ubicacion.x},
        "puede_crear_ficha": vinculacion.puede_crear_ficha(publicacion, request.user),
        "puede_retirar_suelta": resolucion.puede_retirar_suelta(publicacion, request.user),
        "ficha_visible": bool(publicacion.ficha and puede_ver(request.user, publicacion.ficha)),
    }
    contexto["puede_cerrar"] = avistamientos.puede_cerrar(publicacion, request.user)
    contexto["caducado"] = avistamientos.esta_caducado(publicacion)
    if servicios.puede_derivar(publicacion, request.user):
        contexto["puede_derivar"] = True
        contexto["texto_cav"] = servicios.texto_para_el_cav(publicacion)
    return render(request, "publicaciones/detalle.html", contexto)


@cuenta_habilitada
@limite_publicaciones
def publicar_hallazgo(request):
    if request.method == "POST":
        form = HallazgoForm(request.POST, request.FILES)
        if form.is_valid():
            datos = form.cleaned_data
            punto = Point(datos["longitud"], datos["latitud"], srid=4326)
            try:
                publicacion = servicios.publicar_hallazgo(
                    request.user,
                    animal=form.datos_animal(),
                    archivo=datos["foto"],
                    punto=punto,
                    estado_aparente=datos["estado_aparente"],
                    descripcion=datos["descripcion"],
                    tiene_consigo=datos["tiene_consigo"],
                    recorte=de_la_foto(datos["recortes"], 0),
                )
            except ImagenInvalida as error:
                form.add_error("foto", str(error))
            else:
                return _destino(publicacion)
    else:
        form = HallazgoForm()
    contexto = {"form": form, "paso_inicial": form.paso_con_error() if form.is_bound else 1}
    return render(request, "publicaciones/publicar_hallazgo.html", contexto)


@cuenta_habilitada
@limite_publicaciones
def publicar_peligroso(request):
    """Avisar de un animal peligroso."""
    if request.method == "POST":
        form = PeligrosoForm(request.POST, request.FILES)
        if form.is_valid():
            datos = form.cleaned_data
            punto = Point(datos["longitud"], datos["latitud"], srid=4326)
            try:
                publicacion = servicios.publicar_peligroso(
                    request.user,
                    archivo=datos["foto"],
                    punto=punto,
                    cantidad=datos["cantidad_estimada"],
                    especie=datos["especie"],
                    estado_aparente=datos["estado_aparente"],
                    descripcion=datos["descripcion"],
                    recorte=de_la_foto(datos["recortes"], 0),
                )
            except ImagenInvalida as error:
                form.add_error("foto", str(error))
            else:
                if publicacion.ficha_id:  # un solo perro o gato: se ofrecen las candidatas
                    return _destino(publicacion)
                return redirect("publicaciones:detalle", pk=publicacion.pk)
    else:
        form = PeligrosoForm()
    return render(request, "publicaciones/publicar_peligroso.html", {"form": form})


@cuenta_habilitada
@limite_publicaciones
def publicar_silvestre(request):
    """Reportar fauna silvestre: se guarda sin ficha y solo lo ven autor y moderadores."""
    if request.method == "POST":
        form = SilvestreForm(request.POST, request.FILES)
        if form.is_valid():
            datos = form.cleaned_data
            punto = Point(datos["longitud"], datos["latitud"], srid=4326)
            try:
                publicacion = servicios.publicar_silvestre(
                    request.user,
                    archivo=datos["foto"],
                    punto=punto,
                    cantidad=datos["cantidad_estimada"],
                    estado_aparente=datos["estado_aparente"],
                    descripcion=datos["descripcion"],
                )
            except ImagenInvalida as error:
                form.add_error("foto", str(error))
            else:
                return redirect("publicaciones:detalle", pk=publicacion.pk)
    else:
        form = SilvestreForm()
    return render(request, "publicaciones/publicar_silvestre.html", {"form": form})


@panel_requerido
def silvestres(request):
    """Los avistamientos de fauna silvestre vigentes, en el panel de moderación.

    Sin los vencidos: cuentan como cerrados, igual que en las estadísticas y en el mapa.
    """
    publicaciones = avistamientos.sin_caducados(
        Publicacion.objects.filter(
            tipo=Publicacion.Tipo.SILVESTRE, estado=Publicacion.Estado.VIGENTE
        )
    ).order_by("-fecha")
    return render(request, "publicaciones/silvestres.html", {"publicaciones": publicaciones})


@require_POST
@cuenta_habilitada
def cerrar_avistamiento(request, pk):
    """Cierra un avistamiento: lo puede el autor o un moderador."""
    publicacion = get_object_or_404(Publicacion, pk=pk)
    try:
        avistamientos.cerrar(publicacion, request.user)
    except PermissionError:
        raise Http404 from None
    if publicacion.autor_id == request.user.pk:
        return redirect("publicaciones:mis_publicaciones")
    return redirect("publicaciones:detalle", pk=publicacion.pk)


@require_POST
@cuenta_habilitada
def marcar_derivado(request, pk):
    """«Ya lo envié»: el autor declara que derivó el avistamiento al CAV."""
    publicacion = get_object_or_404(Publicacion, pk=pk)
    if not servicios.marcar_derivado(publicacion, request.user):
        raise Http404
    return redirect("publicaciones:detalle", pk=publicacion.pk)


@cuenta_habilitada
@limite_publicaciones
def alta_adopcion(request):
    tiene_domicilio = ubicacion.punto_de_domicilio(request.user) is not None
    if request.method == "POST":
        form = AltaAdopcionForm(request.POST, request.FILES, tiene_domicilio=tiene_domicilio)
        if form.is_valid():
            datos = form.cleaned_data
            punto = None
            if datos["latitud"] is not None and datos["longitud"] is not None:
                punto = Point(datos["longitud"], datos["latitud"], srid=4326)
            try:
                publicacion = servicios.alta_en_adopcion(
                    request.user,
                    animal=form.datos_ficha(),
                    archivos=datos["fotos"],
                    recortes=datos["recortes"],
                    punto=punto,
                    descripcion=datos["descripcion"],
                    telefono_visible=datos["telefono_visible"],
                )
            except ImagenInvalida as error:
                form.add_error("fotos", str(error))
            except DomicilioInvalido as error:
                form.add_error("latitud", str(error))
            else:
                return _destino(publicacion)
    else:
        form = AltaAdopcionForm(tiene_domicilio=tiene_domicilio)
    contexto = {
        "form": form,
        "tiene_domicilio": tiene_domicilio,
        "paso_inicial": form.paso_con_error() if form.is_bound else 1,
    }
    return render(request, "publicaciones/alta_adopcion.html", contexto)


def _destino(publicacion):
    """Tras publicar: si hay candidatas, primero se muestran; si no, va al detalle."""
    if vinculacion.proponer_coincidencias(publicacion):
        return redirect("publicaciones:candidatas", pk=publicacion.pk)
    return redirect("publicaciones:detalle", pk=publicacion.pk)


@login_required
@cuenta_habilitada
def candidatas(request, pk):
    publicacion = get_object_or_404(Publicacion, pk=pk, autor=request.user)
    coincidencias = publicacion.coincidencias.select_related("ficha")
    if request.method == "POST":
        ficha_id = request.POST.get("ficha")
        if ficha_id:  # Eligió una candidata
            coincidencia = get_object_or_404(coincidencias, ficha_id=ficha_id)
            vinculacion.vincular(publicacion, coincidencia.ficha, request.user)
        return redirect("publicaciones:detalle", pk=publicacion.pk)  # "Ninguna corresponde"
    return render(
        request,
        "publicaciones/candidatas.html",
        {"publicacion": publicacion, "coincidencias": coincidencias},
    )


@login_required
@cuenta_habilitada
@require_POST
def cambiar_urgencia(request, pk):
    """Marca o quita la etiqueta de urgente de una publicación de adopción o tránsito."""
    publicacion = get_object_or_404(
        Publicacion.objects.exclude(estado=Publicacion.Estado.ELIMINADA).select_related("ficha"),
        pk=pk,
    )
    try:
        urgente.marcar(publicacion, request.user, urgente=request.POST.get("accion") == "marcar")
    except PermissionError:
        raise PermissionDenied from None
    return redirect("publicaciones:detalle", pk=publicacion.pk)


@login_required
@cuenta_habilitada
@require_POST
def responder_coincidencia(request, pk):
    coincidencia = get_object_or_404(Coincidencia, pk=pk)
    confirmar = request.POST.get("accion") == "confirmar"
    try:
        vinculacion.responder(coincidencia, request.user, confirmar=confirmar)
    except PermissionError:
        raise PermissionDenied from None
    except FusionNoPermitida as error:  # no se confirmó nada: se muestra el motivo
        contexto = {"coincidencias": vinculacion.pendientes_para(request.user), "error": str(error)}
        return render(request, "publicaciones/coincidencias.html", contexto)
    return redirect("publicaciones:coincidencias")


@login_required
@cuenta_habilitada
def desvincular(request, pk):
    publicacion = get_object_or_404(
        Publicacion.objects.exclude(estado=Publicacion.Estado.ELIMINADA).select_related("ficha"),
        pk=pk,
    )
    if not vinculacion.puede_desvincular(publicacion, request.user):
        raise PermissionDenied
    if request.method == "POST":  # sin POST (o si cancela) no se cambia nada
        vinculacion.desvincular(publicacion, request.user)
        return redirect("publicaciones:detalle", pk=publicacion.pk)
    return render(request, "publicaciones/desvincular_confirmar.html", {"publicacion": publicacion})


def _volver_desde(usuario, ficha):
    """La ficha, si quien resuelve la puede ver; si no (ficha privada), el listado."""
    if puede_ver(usuario, ficha):
        return reverse("fichas:detalle", args=[ficha.pk])
    return reverse("publicaciones:perdidos")


MENSAJE_SIN_RESULTADO = "Elegí cómo terminó el caso."


def _resultado_del_pedido(request):
    """Cómo terminó el caso, según el pedido; sin elegir, "resuelto". None si no es válido."""
    resultado = request.POST.get("resultado") or Publicacion.Resultado.RESUELTO
    return resultado if resultado in Publicacion.Resultado.values else None


def _cierre(request, volver, error=""):
    """La pantalla que pide confirmar el cierre y cómo terminó."""
    contexto = {
        "volver": volver,
        "resultados": Publicacion.Resultado.choices,
        "error": error,
    }
    return render(request, "publicaciones/resolver_caso_confirmar.html", contexto)


@login_required
@cuenta_habilitada
def resolver_caso(request, pk):
    """Cierra el caso de extravío de la ficha (CU-14), después de pedir confirmación."""
    ficha = get_object_or_404(FichaAnimal, pk=pk)
    if not resolucion.puede_resolver(request.user, ficha):
        raise PermissionDenied
    volver = _volver_desde(request.user, ficha)
    if request.method == "POST":  # sin POST (o si cancela) no se cambia nada
        resultado = _resultado_del_pedido(request)
        if resultado is None:
            return _cierre(request, volver, MENSAJE_SIN_RESULTADO)
        resolucion.resolver_caso(ficha, request.user, resultado)
        return redirect(volver)
    return _cierre(request, volver)


@login_required
@cuenta_habilitada
def retirar_suelta(request, pk):
    """Retira una publicación que quedó sin ficha, después de pedir confirmación."""
    publicacion = get_object_or_404(Publicacion, pk=pk)
    if not resolucion.puede_retirar_suelta(publicacion, request.user):
        raise PermissionDenied
    volver = reverse("publicaciones:mis_publicaciones")
    if request.method == "POST":  # sin POST (o si cancela) no se cambia nada
        resultado = _resultado_del_pedido(request)
        if resultado is None:
            return _cierre(request, volver, MENSAJE_SIN_RESULTADO)
        resolucion.retirar_suelta(publicacion, request.user, resultado)
        return redirect(volver)
    return _cierre(request, volver)


@login_required
@cuenta_habilitada
def confirmar_dueno(request, pk):
    """Confirma que el autor de un extravío es el dueño (CU-14, extensión 2A)."""
    extravio = get_object_or_404(Publicacion.objects.select_related("ficha", "autor"), pk=pk)
    ficha = extravio.ficha
    if ficha is None or not resolucion.puede_confirmar_dueno(request.user, ficha):
        raise PermissionDenied
    if not resolucion.extravios_del_caso(ficha).filter(pk=extravio.pk).exists():
        raise Http404
    if request.method == "POST":  # sin POST (o si cancela) no se cambia nada
        resolucion.confirmar_dueno(ficha, extravio, request.user)
        return redirect(_volver_desde(request.user, ficha))
    contexto = {"extravio": extravio, "volver": _volver_desde(request.user, ficha)}
    return render(request, "publicaciones/confirmar_dueno.html", contexto)


@login_required
@cuenta_habilitada
def coincidencias(request):
    """Coincidencias que esperan la decisión de esta persona (confirmar o descartar)."""
    contexto = {"coincidencias": vinculacion.pendientes_para(request.user)}
    return render(request, "publicaciones/coincidencias.html", contexto)


POR_PAGINA = 12


def _listado(request, plantilla, publicaciones, contexto):
    """Muestra una página del listado; si la pide htmx ("Ver más"), solo sus tarjetas."""
    consulta = request.GET.copy()
    consulta.pop("pagina", None)
    contexto |= {
        "pagina": Paginator(publicaciones, POR_PAGINA).get_page(request.GET.get("pagina")),
        "consulta": consulta.urlencode(),
        "filtros": request.GET,
        "especies": FichaAnimal.Especie.choices,
        "tamanos": FichaAnimal.Tamano.choices,
    }
    if request.headers.get("HX-Request"):
        plantilla = "publicaciones/_pagina_listado.html"
    return render(request, plantilla, contexto)


def perdidos(request):
    """Listado público de perdidos (CU-20): visitantes incluidos, sin cambios en el sistema."""
    filtros = request.GET
    punto = listados.punto_desde(filtros.get("lat"), filtros.get("lon"))
    publicaciones = listados.perdidos(
        tipo=filtros.get("tipo", ""),
        especie=filtros.get("especie", ""),
        tamano=filtros.get("tamano", ""),
        punto=punto,
    )
    contexto = {
        "con_punto": punto is not None,
        "tipos": [(t.value, t.label) for t in listados.TIPOS_PERDIDOS],
    }
    return _listado(request, "publicaciones/perdidos.html", publicaciones, contexto)


def disponibles(request):
    """Listado público de disponibles (CU-20): adopción y tránsito, sin orden por cercanía."""
    filtros = request.GET
    publicaciones = listados.disponibles(
        tipo=filtros.get("tipo", ""),
        especie=filtros.get("especie", ""),
        tamano=filtros.get("tamano", ""),
    )
    contexto = {"tipos": [(t.value, t.label) for t in listados.TIPOS_DISPONIBLES]}
    return _listado(request, "publicaciones/disponibles.html", publicaciones, contexto)


@login_required
def mis_publicaciones(request):
    """Las publicaciones vigentes de quien entra, para editarlas o retirarlas (CU-65)."""
    publicaciones = (
        request.user.publicaciones.filter(estado=Publicacion.Estado.VIGENTE)
        .select_related("ficha")
        .order_by("-fecha")
    )
    filas = [
        (publicacion, resolucion.como_se_retira(publicacion, request.user))
        for publicacion in publicaciones
    ]
    return render(request, "publicaciones/mis_publicaciones.html", {"filas": filas})


@cuenta_habilitada
def editar_publicacion(request, pk):
    """Edita una publicación vigente propia (CU-65). Otra persona recibe un 404."""
    publicacion = get_object_or_404(
        request.user.publicaciones, pk=pk, estado=Publicacion.Estado.VIGENTE
    )
    if request.method == "POST":
        form = EditarPublicacionForm(request.POST, instance=publicacion)
        if form.is_valid():
            form.save()
            return redirect("publicaciones:mis_publicaciones")
    else:
        form = EditarPublicacionForm(instance=publicacion)
    contexto = {"form": form, "publicacion": publicacion}
    return render(request, "publicaciones/editar_publicacion.html", contexto)


@login_required
@cuenta_habilitada
@require_POST
def crear_ficha(request, pk):
    """ "Ninguna corresponde" en una publicación suelta: se crea su ficha."""
    publicacion = get_object_or_404(
        Publicacion.objects.exclude(estado=Publicacion.Estado.ELIMINADA), pk=pk
    )
    try:
        ficha = vinculacion.crear_ficha_desde_publicacion(publicacion, request.user)
    except PermissionError:
        raise PermissionDenied from None
    return redirect("fichas:detalle", pk=ficha.pk)
