import time

from constance import config
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.notificaciones.models import PreferenciaNotificacion
from apps.transito import servicios as servicios_transito

from . import eliminacion, servicios
from .decoradores import cuenta_habilitada
from .forms import (
    CambioContrasenaForm,
    CambioCorreoForm,
    DatosHogarForm,
    DomicilioForm,
    NombreUsuarioForm,
    PerfilAdoptanteForm,
    ReenviarConfirmacionForm,
    RegistroForm,
)
from .models import Domicilio, EstadoCuenta, PerfilAdoptante, Sancion, Usuario

MENSAJE_ERROR_GENERAL = "Error al crear cuenta. Revisar nombre de usuario y correo."
MENSAJE_ENVIO_FALLIDO = "No pudimos enviar el correo. Probá de nuevo en unos minutos"
# La cuenta con suspensión permanente que puso bien su contraseña queda "recordada" unos minutos
# para ofrecerle una sola opción: eliminarla (CU-02, extensión 4C).
CLAVE_SESION_ELIMINACION = "eliminacion_cuenta_suspendida"
MINUTOS_PARA_ELIMINAR_SUSPENDIDA = 15


def recordar_para_eliminar(request, usuario_id):
    """Recuerda unos minutos la cuenta con suspensión permanente, sin abrirle la sesión.

    Lo único que puede hacer con eso es eliminarla.
    """
    request.session[CLAVE_SESION_ELIMINACION] = {
        "usuario": usuario_id,
        "hasta": time.time() + MINUTOS_PARA_ELIMINAR_SUSPENDIDA * 60,
    }


class IngresoView(auth_views.LoginView):
    """Inicio de sesión. Recuerda la cuenta con suspensión permanente.

    Si la contraseña es correcta pero la cuenta tiene una suspensión permanente, no se abre la
    sesión: solo se recuerda la cuenta, sin ningún permiso, para poder ofrecerle eliminarla.
    """

    def form_invalid(self, form):
        sancion = form.sancion
        if sancion is not None and sancion.tipo == Sancion.Tipo.PERMANENTE:
            recordar_para_eliminar(self.request, sancion.usuario_id)
        return super().form_invalid(form)

    def form_valid(self, form):
        self.request.session.pop(CLAVE_SESION_ELIMINACION, None)
        return super().form_valid(form)


def registro(request):
    if request.user.is_authenticated:
        return redirect("core:inicio")
    if request.method == "POST":
        form = RegistroForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    usuario = form.save()
            except IntegrityError:
                # Dos envíos a la vez: el segundo choca con el nombre o el correo del primero.
                form.add_error(None, MENSAJE_ERROR_GENERAL)
            else:
                servicios.enviar_correo_confirmacion(usuario, request)
                return redirect("cuentas:registro_listo")
    else:
        form = RegistroForm()
    return render(request, "cuentas/registro.html", {"form": form})


def registro_listo(request):
    return render(request, "cuentas/registro_listo.html")


def confirmar(request, token):
    usuario = servicios.usuario_de_token(token)
    if usuario is None or usuario.estado_cuenta == EstadoCuenta.ELIMINADA:
        return render(request, "cuentas/confirmar_fallida.html", status=400)
    if usuario.estado_cuenta == EstadoCuenta.PENDIENTE:
        usuario.estado_cuenta = EstadoCuenta.ACTIVA
        usuario.save(update_fields=["estado_cuenta"])
    return render(request, "cuentas/confirmar_listo.html")


def reenviar_confirmacion(request):
    if request.method == "POST":
        form = ReenviarConfirmacionForm(request.POST)
        if form.is_valid():
            servicios.reenviar_confirmacion(form.cleaned_data["email"], request)
            return redirect("cuentas:reenvio_listo")
    else:
        form = ReenviarConfirmacionForm()
    return render(request, "cuentas/reenviar.html", {"form": form})


def reenvio_listo(request):
    return render(request, "cuentas/reenvio_listo.html")


@cuenta_habilitada
def domicilio(request):
    if request.method == "POST":
        form = DomicilioForm(request.POST)
        if form.is_valid():
            try:
                servicios.guardar_domicilio(request.user, form.punto())
            except servicios.DomicilioInvalido as error:
                form.add_error(None, str(error))
            else:
                return redirect(f"{reverse('cuentas:perfil')}?guardado=1")
    else:
        form = DomicilioForm()
    # Al navegador solo llega el punto desplazado: el exacto nunca sale del servidor.
    registro = Domicilio.objects.filter(usuario=request.user).first()
    centro = None
    if registro:
        centro = {"lat": registro.ubicacion_desplazada.y, "lng": registro.ubicacion_desplazada.x}
    contexto = {
        "form": form,
        "centro": centro,
        "radio": config.RADIO_DOMICILIO_METROS,
    }
    return render(request, "cuentas/domicilio.html", contexto)


@cuenta_habilitada
def perfil(request):
    domicilio = Domicilio.objects.filter(usuario=request.user).first()
    contexto = {
        "domicilio": domicilio,
        "tiene_domicilio": domicilio is not None,
        "hogar_completo": domicilio is not None and domicilio.hogar_completo,
        "tiene_perfil_adoptante": PerfilAdoptante.objects.filter(usuario=request.user).exists(),
        "es_hogar_de_transito": servicios_transito.es_hogar_de_transito(request.user),
        "avisos_desactivados": PreferenciaNotificacion.objects.filter(
            usuario=request.user, activa=False
        ).count(),
        "guardado": request.GET.get("guardado") == "1",
    }
    return render(request, "cuentas/perfil.html", contexto)


@cuenta_habilitada
def datos_hogar(request):
    # Quien viene del perfil de adopción o del de tránsito vuelve allí.
    destinos = {"adopcion": "cuentas:perfil_adoptante", "transito": "transito:perfil_transito"}
    volver_url = reverse(destinos.get(request.GET.get("volver"), "cuentas:perfil"))
    domicilio = Domicilio.objects.filter(usuario=request.user).first()
    if domicilio is None:
        # Los datos del hogar cuelgan del domicilio: primero hay que registrarlo.
        contexto = {"sin_domicilio": True, "volver_url": volver_url}
        return render(request, "cuentas/datos_hogar.html", contexto)
    if request.method == "POST":
        form = DatosHogarForm(request.POST, instance=domicilio)
        if form.is_valid():
            form.save()
            return redirect(f"{volver_url}?guardado=1")
    else:
        form = DatosHogarForm(instance=domicilio)
    return render(request, "cuentas/datos_hogar.html", {"form": form, "volver_url": volver_url})


@cuenta_habilitada
def perfil_adoptante(request):
    faltantes = []
    if request.method == "POST":
        form = PerfilAdoptanteForm(request.POST)
        if form.is_valid():
            try:
                servicios.guardar_perfil_adoptante(
                    request.user, form.cleaned_data["experiencia_previa"]
                )
            except servicios.PerfilAdoptanteIncompleto as error:
                faltantes = error.faltantes
            except servicios.PerfilAdoptanteInvalido as error:
                form.add_error("experiencia_previa", str(error))
            else:
                return redirect(f"{reverse('cuentas:perfil')}?guardado=1")
    else:
        perfil = PerfilAdoptante.objects.filter(usuario=request.user).first()
        inicial = perfil.experiencia_previa if perfil else ""
        form = PerfilAdoptanteForm(initial={"experiencia_previa": inicial})
    domicilio = Domicilio.objects.filter(usuario=request.user).first()
    contexto = {
        "form": form,
        "faltantes": faltantes,
        "domicilio": domicilio,
        "hogar_completo": domicilio is not None and domicilio.hogar_completo,
        "puede_postularse": servicios.puede_postularse_a_adoptar(request.user),
        "max_caracteres": servicios.MAX_EXPERIENCIA_PREVIA,
        "guardado": request.GET.get("guardado") == "1",
    }
    return render(request, "cuentas/perfil_adoptante.html", contexto)


@cuenta_habilitada
def editar_perfil(request):
    if request.method == "POST":
        form = NombreUsuarioForm(request.POST, usuario=request.user)
        if form.is_valid():
            try:
                form.save()
            except ValidationError as error:
                form.add_error("nombre_usuario", error)
            else:
                return redirect(f"{reverse('cuentas:perfil')}?guardado=1")
    else:
        form = NombreUsuarioForm(
            initial={"nombre_usuario": request.user.nombre_usuario}, usuario=request.user
        )
    return render(request, "cuentas/editar_perfil.html", {"form": form})


@cuenta_habilitada
def cambiar_contrasena(request):
    if request.method == "POST":
        form = CambioContrasenaForm(request.user, request.POST)
        if form.is_valid():
            usuario = form.save()
            # Mantiene abierta la sesión actual; las demás quedan cerradas.
            update_session_auth_hash(request, usuario)
            return redirect(f"{reverse('cuentas:perfil')}?guardado=1")
    else:
        form = CambioContrasenaForm(request.user)
    return render(request, "cuentas/cambiar_contrasena.html", {"form": form})


def confirmar_correo(request, token):
    try:
        servicios.confirmar_cambio_correo(token)
    except servicios.CambioCorreoInvalido as error:
        return render(request, "cuentas/correo_fallido.html", {"motivo": str(error)}, status=400)
    return render(request, "cuentas/correo_confirmado.html")


@cuenta_habilitada
def cambiar_correo(request):
    if request.method == "POST":
        form = CambioCorreoForm(request.POST)
        if form.is_valid():
            try:
                enviado = servicios.solicitar_cambio_correo(
                    request.user, form.cleaned_data["email"], request
                )
            except servicios.CambioCorreoInvalido as error:
                form.add_error("email", str(error))
            else:
                if enviado:
                    return redirect("cuentas:cambiar_correo_enviado")
                form.add_error(None, MENSAJE_ENVIO_FALLIDO)
    else:
        form = CambioCorreoForm()
    return render(request, "cuentas/cambiar_correo.html", {"form": form})


@cuenta_habilitada
def cambiar_correo_enviado(request):
    return render(request, "cuentas/cambiar_correo_enviado.html")


@login_required
def eliminar_cuenta(request):
    """Eliminar la cuenta: informa, pide confirmación y elimina.

    Cancelar es volver al perfil: no hay nada que deshacer. Sirve también a quien tiene una
    suspensión permanente, por eso no usa "cuenta_habilitada".
    """
    impedimentos = eliminacion.impedimentos_para_eliminar(request.user)
    if request.method == "POST" and not impedimentos:
        try:
            eliminacion.eliminar_cuenta(request.user)
        except eliminacion.EliminacionNoPermitida as error:
            # Algo cambió entre que se abrió la pantalla y se confirmó.
            impedimentos = list(error.impedimentos)
        else:
            logout(request)
            return redirect("cuentas:cuenta_eliminada")
    contexto = {
        "impedimentos": impedimentos,
        "volver_url": reverse("cuentas:perfil"),
        "volver_texto": "Volver al perfil",
    }
    return render(request, "cuentas/eliminar_cuenta.html", contexto)


def _cuenta_con_suspension_permanente(request):
    """La cuenta que el ingreso recordó, si todavía puede eliminarse por esta vía; si no, None.

    Tiene que haberse recordado hace menos de MINUTOS_PARA_ELIMINAR_SUSPENDIDA, estar activa y
    seguir con una suspensión permanente vigente.
    """
    recordada = request.session.get(CLAVE_SESION_ELIMINACION)
    if not recordada or recordada["hasta"] < time.time():
        return None
    usuario = Usuario.objects.filter(
        pk=recordada["usuario"], estado_cuenta=EstadoCuenta.ACTIVA
    ).first()
    if usuario is None:
        return None
    sancion = servicios.sancion_vigente(usuario)
    if sancion is None or sancion.tipo != Sancion.Tipo.PERMANENTE:
        return None
    return usuario


def eliminar_cuenta_suspendida(request):
    """Eliminar la cuenta con suspensión permanente, sin sesión.

    La persona puso bien su contraseña en el ingreso, que recordó la cuenta unos minutos. No
    tiene sesión ni ningún otro permiso: lo único que puede hacer es eliminarla.
    """
    usuario = _cuenta_con_suspension_permanente(request)
    if usuario is None:
        request.session.pop(CLAVE_SESION_ELIMINACION, None)
        return redirect("cuentas:login")
    impedimentos = eliminacion.impedimentos_para_eliminar(usuario)
    if request.method == "POST" and not impedimentos:
        try:
            eliminacion.eliminar_cuenta(usuario)
        except eliminacion.EliminacionNoPermitida as error:
            impedimentos = list(error.impedimentos)
        else:
            request.session.flush()
            return redirect("cuentas:cuenta_eliminada")
    contexto = {
        "impedimentos": impedimentos,
        "volver_url": reverse("cuentas:login"),
        "volver_texto": "Volver al ingreso",
    }
    return render(request, "cuentas/eliminar_cuenta.html", contexto)


def cuenta_eliminada(request):
    return render(request, "cuentas/cuenta_eliminada.html")
