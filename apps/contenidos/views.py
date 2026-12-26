"""Caniles de Zoonosis (CU-38) y directorio de contactos útiles (CU-60 y CU-61)."""

from functools import wraps

from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.cuentas.decoradores import cuenta_habilitada
from apps.cuentas.moderacion import puede_moderar

from . import caniles
from .forms import ContactoForm, EstadoCanilForm
from .models import ContactoUtil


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
        form.save()
        return _volver_al_directorio("guardado")
    contexto = {"form": form, "contacto": contacto}
    return render(request, "contenidos/editar_contacto.html", contexto)


@administra_contactos
def eliminar_contacto(request, pk):
    """Elimina una entrada: GET pregunta, POST elimina."""
    contacto = get_object_or_404(ContactoUtil, pk=pk)
    if request.method == "POST":
        contacto.delete()
        return _volver_al_directorio("eliminado")
    return render(request, "contenidos/eliminar_contacto.html", {"contacto": contacto})
