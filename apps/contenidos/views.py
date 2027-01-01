"""Novedades (CU-36), alertas (CU-37), caniles (CU-38) y contactos útiles (CU-60 y CU-61)."""

from functools import wraps
from urllib.parse import urlencode

from django.contrib.admin.models import ADDITION, CHANGE, DELETION
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.cuentas.decoradores import cuenta_habilitada
from apps.cuentas.moderacion import puede_moderar
from apps.moderacion.auditoria import registrar_accion

from . import calendario, caniles, novedades
from .forms import AlertaForm, ContactoForm, EstadoCanilForm, NovedadForm
from .models import ContactoUtil, ContenidoInformativo


def ver_caniles(request):
    """El último estado publicado; lo ve cualquiera, también sin sesión."""
    contexto = {
        "estado": caniles.estado_actual(),
        "puede_actualizar": caniles.puede_actualizar(request.user),
        "actualizado": request.GET.get("hecho") == "actualizado",
    }
    return render(request, "contenidos/caniles.html", contexto)


@cuenta_habilitada
def actualizar_caniles(request):
    """Zoonosis o un administrador carga las cantidades nuevas; arranca con las actuales."""
    if not caniles.puede_actualizar(request.user):
        raise PermissionDenied
    estado = caniles.estado_actual()
    iniciales = {
        campo: getattr(estado, campo) for campo in EstadoCanilForm.base_fields if estado is not None
    }
    form = EstadoCanilForm(request.POST or None, initial=iniciales)
    if request.method == "POST" and form.is_valid():
        caniles.actualizar(request.user, **form.cleaned_data)
        return redirect(f"{reverse('contenidos:caniles')}?hecho=actualizado")
    return render(request, "contenidos/actualizar_caniles.html", {"form": form})


def ver_contactos(request):
    """El directorio, agrupado por tipo; lo ve cualquiera, también sin sesión."""
    contactos = list(ContactoUtil.objects.all())
    grupos = [
        {"nombre": nombre, "contactos": [c for c in contactos if c.tipo == tipo]}
        for tipo, nombre in ContactoUtil.Tipo.choices
    ]
    contexto = {
        "grupos": [grupo for grupo in grupos if grupo["contactos"]],
        "puede_administrar": puede_moderar(request.user),
        "hecho": request.GET.get("hecho"),
    }
    return render(request, "contenidos/contactos.html", contexto)


def ver_contacto(request, pk):
    """Una entrada con sus medios; la de Zoonosis muestra además los caniles (3A)."""
    contacto = get_object_or_404(ContactoUtil, pk=pk)
    contexto = {"contacto": contacto, "puede_administrar": puede_moderar(request.user)}
    if contacto.tipo == ContactoUtil.Tipo.ZOONOSIS:
        contexto["con_caniles"] = True
        contexto["estado"] = caniles.estado_actual()
        contexto["puede_actualizar"] = caniles.puede_actualizar(request.user)
    return render(request, "contenidos/contacto.html", contexto)


def administra_contactos(vista):
    """Solo moderadores y administradores (CU-61)."""

    @wraps(vista)
    def envuelta(request, *args, **kwargs):
        if not puede_moderar(request.user):
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return cuenta_habilitada(envuelta)


def _volver_al_directorio(hecho):
    return redirect(f"{reverse('contenidos:contactos')}?hecho={hecho}")


@administra_contactos
def editar_contacto(request, pk=None):
    """Agrega una entrada o, con "pk", modifica la que ya existe."""
    contacto = get_object_or_404(ContactoUtil, pk=pk) if pk else None
    datos = request.POST if request.method == "POST" else None
    form = ContactoForm(datos, instance=contacto)
    if form.is_valid():
        es_nuevo = contacto is None
        form.save()
        registrar_accion(
            request.user,
            form.instance,
            "Contacto útil agregado." if es_nuevo else "Contacto útil modificado.",
            ADDITION if es_nuevo else CHANGE,
        )
        return _volver_al_directorio("guardado")
    contexto = {"form": form, "contacto": contacto}
    return render(request, "contenidos/editar_contacto.html", contexto)


@administra_contactos
def eliminar_contacto(request, pk):
    """Elimina una entrada: GET pregunta, POST elimina."""
    contacto = get_object_or_404(ContactoUtil, pk=pk)
    if request.method == "POST":
        registrar_accion(request.user, contacto, "Contacto útil eliminado.", DELETION)
        contacto.delete()
        return _volver_al_directorio("eliminado")
    return render(request, "contenidos/eliminar_contacto.html", {"contacto": contacto})


def ver_novedades(request):
    """El listado de novedades y eventos, con filtro por categoría; lo ve cualquiera."""
    categoria = request.GET.get("categoria", "")
    paginador = Paginator(novedades.listado(categoria), novedades.POR_PAGINA)
    contexto = {
        "pagina": paginador.get_page(request.GET.get("pagina")),
        "categorias": ContenidoInformativo.Categoria.choices,
        "categoria": categoria,
        "filtro": urlencode({"categoria": categoria}),
        "puede_publicar": novedades.puede_publicar(request.user),
    }
    return render(request, "contenidos/novedades.html", contexto)


def ver_novedad(request, pk):
    """Una novedad, un evento o una alerta; los eventos por venir se pueden agendar."""
    contenido = get_object_or_404(ContenidoInformativo, pk=pk)
    se_agenda = contenido.fecha_evento is not None and not contenido.ya_paso
    contexto = {
        "contenido": contenido,
        "enlace_google": calendario.enlace_google(contenido) if se_agenda else "",
        "publicada": request.GET.get("publicada") == "1",
        "puede_finalizar": novedades.puede_finalizar(request.user, contenido),
        "finalizada": request.GET.get("finalizada") == "1",
    }
    return render(request, "contenidos/novedad.html", contexto)


@cuenta_habilitada
def finalizar_alerta(request, pk):
    """Finalizar una alerta antes de su vigencia (CU-37, 4B): GET pregunta, POST finaliza."""
    alerta = get_object_or_404(ContenidoInformativo, pk=pk, tipo=ContenidoInformativo.Tipo.ALERTA)
    if not novedades.puede_finalizar(request.user, alerta):
        raise PermissionDenied
    if request.method == "POST":
        novedades.finalizar_alerta(request.user, alerta)
        return redirect(f"{reverse('contenidos:novedad', args=[alerta.pk])}?finalizada=1")
    return render(request, "contenidos/finalizar_alerta.html", {"alerta": alerta})


def agendar(request, pk):
    """Descarga el evento como archivo iCalendar."""
    evento = get_object_or_404(ContenidoInformativo, pk=pk, tipo=ContenidoInformativo.Tipo.EVENTO)
    return HttpResponse(
        calendario.archivo_ics(evento),
        content_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="evento-{evento.pk}.ics"'},
    )


def _cargar_contenido(request, clase_form, publicar, plantilla):
    """Muestra el formulario y, si está completo, publica y lleva al contenido."""
    if not novedades.puede_publicar(request.user):
        raise PermissionDenied
    form = clase_form(request.POST if request.method == "POST" else None)
    if form.is_valid():
        contenido = publicar(request.user, **form.cleaned_data)
        return redirect(f"{reverse('contenidos:novedad', args=[contenido.pk])}?publicada=1")
    return render(request, plantilla, {"form": form})


@cuenta_habilitada
def publicar_novedad(request):
    """Cargar una novedad o un evento y publicarlo."""
    return _cargar_contenido(
        request, NovedadForm, novedades.publicar, "contenidos/publicar_novedad.html"
    )


@cuenta_habilitada
def emitir_alerta(request):
    """Cargar una alerta sanitaria y fijarla en el encabezado (CU-37)."""
    return _cargar_contenido(
        request, AlertaForm, novedades.emitir_alerta, "contenidos/emitir_alerta.html"
    )
