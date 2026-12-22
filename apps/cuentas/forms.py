import logging

from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.contrib.gis.geos import Point
from django.core.cache import caches
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.filtros import NoOfensivo

from . import servicios
from .models import (
    CAMPOS_HOGAR,
    Domicilio,
    EstadoCuenta,
    Rol,
    Sancion,
    TipoVivienda,
    Usuario,
    normalizar_email,
)

logger = logging.getLogger(__name__)

# Textos exactos de las extensiones de CU-01.
MENSAJE_CONDICIONES = "Debe aceptar las condiciones de uso y la política de datos"
MENSAJE_CLAVE_CORTA = "La contraseña debe tener al menos 10 caracteres"
MENSAJE_CLAVES_DISTINTAS = "Las contraseñas no coinciden"
MENSAJE_CLAVE_ACTUAL_INCORRECTA = "La contraseña actual es incorrecta"
MENSAJE_NOMBRE_OFENSIVO = "Nombre ofensivo"
MENSAJE_NOMBRE_USADO = "Nombre ya usado"
MENSAJE_HOGAR_VIVIENDA = "Elegí el tipo de vivienda"
MENSAJE_HOGAR_PATIO = "Indicá si tu vivienda tiene patio"
MENSAJE_HOGAR_CONVIVIENTES = "Indicá cuántas personas viven con vos (puede ser 0)"
MENSAJE_HOGAR_NINOS = "Indicá si hay niños en tu hogar"
MENSAJE_HOGAR_MASCOTAS = "Indicá cuántas mascotas tenés (puede ser 0)"
MENSAJE_CORREO_USADO = servicios.MENSAJE_CORREO_USADO
MENSAJE_CORREO_SUSPENDIDO = servicios.MENSAJE_CORREO_SUSPENDIDO
MENSAJE_LOGIN_INVALIDO = "Correo o contraseña incorrectos"
MENSAJE_CUENTA_PENDIENTE = (
    "Tu cuenta todavía no está confirmada. Abrí el enlace que te enviamos por correo."
)
MENSAJE_CUENTA_SUSPENDIDA = "Tu cuenta está suspendida"


class RegistroForm(forms.Form):
    """Registro de un visitante. Crea la cuenta como pendiente."""

    nombre_usuario = forms.CharField(
        label="Nombre de usuario",
        max_length=150,
        validators=[NoOfensivo(MENSAJE_NOMBRE_OFENSIVO)],
    )
    email = forms.EmailField(label="Correo electrónico")
    password1 = forms.CharField(
        label="Contraseña",
        strip=False,
        widget=forms.PasswordInput,
    )
    password2 = forms.CharField(
        label="Confirmar contraseña",
        strip=False,
        widget=forms.PasswordInput,
    )
    acepta_condiciones = forms.BooleanField(
        label="Acepto las condiciones de uso y la política de datos",
        error_messages={"required": MENSAJE_CONDICIONES},
    )

    def clean_nombre_usuario(self):
        nombre = self.cleaned_data["nombre_usuario"]
        if Usuario.objects.filter(nombre_usuario__iexact=nombre).exists():
            raise ValidationError(MENSAJE_NOMBRE_USADO, code="nombre_usado")
        return nombre

    def clean_email(self):
        email = normalizar_email(self.cleaned_data["email"])
        if Usuario.objects.filter(email__iexact=email).exists():
            raise ValidationError(MENSAJE_CORREO_USADO, code="correo_usado")
        if servicios.correo_con_suspension_permanente(email):
            raise ValidationError(MENSAJE_CORREO_SUSPENDIDO, code="correo_suspendido")
        return email

    def clean_password1(self):
        clave = self.cleaned_data["password1"]
        usuario = Usuario(email=self.cleaned_data.get("email", ""))
        try:
            validate_password(clave, usuario)
        except ValidationError as error:
            mensajes = []
            for detalle in error.error_list:
                if detalle.code == "password_too_short":
                    mensajes.append(MENSAJE_CLAVE_CORTA)
                else:
                    mensajes.extend(detalle.messages)
            raise ValidationError(mensajes) from error
        return clave

    def clean(self):
        datos = super().clean()
        clave1, clave2 = datos.get("password1"), datos.get("password2")
        if clave1 and clave2 and clave1 != clave2:
            self.add_error("password2", MENSAJE_CLAVES_DISTINTAS)
        return datos

    def save(self):
        datos = self.cleaned_data
        return Usuario.objects.create_user(
            datos["email"],
            datos["nombre_usuario"],
            datos["password1"],
            acepto_condiciones_at=timezone.now(),
        )


class ReenviarConfirmacionForm(forms.Form):
    email = forms.EmailField(label="Correo electrónico")

    def clean_email(self):
        return normalizar_email(self.cleaned_data["email"])


class InicioSesionForm(AuthenticationForm):
    """Inicio de sesión con el correo.
    El campo se sigue llamando "username" porque así lo espera Django, pero ahí va el correo.
    """

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": MENSAJE_LOGIN_INVALIDO,
    }
    # Pasa a True cuando la clave es correcta pero la cuenta sigue sin confirmar.
    cuenta_pendiente = False
    # La sanción vigente, cuando la clave es correcta pero la cuenta está suspendida.
    sancion = None

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        sancion = servicios.sancion_vigente(user)
        if sancion is not None:
            self.sancion = sancion
            raise ValidationError(MENSAJE_CUENTA_SUSPENDIDA, code="cuenta_suspendida")

    def clean(self):
        try:
            return super().clean()
        except ValidationError:
            if not self._es_cuenta_pendiente():
                raise
            self.cuenta_pendiente = True
            raise ValidationError(MENSAJE_CUENTA_PENDIENTE, code="cuenta_pendiente") from None

    def _es_cuenta_pendiente(self):
        """True solo si la clave es la correcta: así no se revela qué correos existen."""
        email = self.cleaned_data.get("username")
        clave = self.cleaned_data.get("password")
        if not email or not clave:
            return False
        usuario = Usuario.objects.filter(
            email=normalizar_email(email), estado_cuenta=EstadoCuenta.PENDIENTE
        ).first()
        return usuario is not None and usuario.check_password(clave)


class NuevaContrasenaForm(SetPasswordForm):
    """Nueva contraseña, después de abrir el enlace de recuperación (CU-02).

    Las reglas de largo y similitud son las del registro (AUTH_PASSWORD_VALIDATORS).
    """

    error_messages = {
        **SetPasswordForm.error_messages,
        "password_mismatch": MENSAJE_CLAVES_DISTINTAS,
    }


class RecuperarContrasenaForm(PasswordResetForm):
    """Pide el correo para enviar el enlace de recuperación (CU-02).

    Solo las cuentas activas reciben el enlace, y una vez cada 5 minutos. La pantalla
    responde siempre igual: no se revela qué correos están registrados.
    """

    def get_users(self, email):
        for usuario in super().get_users(email):
            clave = f"recuperar-contrasena:{usuario.pk}"
            if caches["reenvios"].add(clave, True, servicios.ESPERA_RECUPERACION_SEGUNDOS):
                yield usuario

    def send_mail(self, *args, **kwargs):
        try:
            super().send_mail(*args, **kwargs)
        except OSError:
            logger.exception("No se pudo enviar el correo de recuperación")


MENSAJE_PUNTO_DOMICILIO = "Marcá dónde vivís en el mapa o con el GPS"


class DomicilioForm(forms.Form):
    """Pantalla "Mi domicilio" (CU-03): el punto que la persona marca en el mapa."""

    latitud = forms.FloatField(required=False, min_value=-90, max_value=90)
    longitud = forms.FloatField(required=False, min_value=-180, max_value=180)

    def clean(self):
        datos = super().clean()
        hay_error = "latitud" in self.errors or "longitud" in self.errors
        falta_alguna = datos.get("latitud") is None or datos.get("longitud") is None
        if falta_alguna and not hay_error:
            self.add_error("latitud", MENSAJE_PUNTO_DOMICILIO)
        return datos

    def punto(self):
        """El punto marcado en el mapa."""
        return Point(self.cleaned_data["longitud"], self.cleaned_data["latitud"], srid=4326)


def _si_no(etiqueta, mensaje):
    return forms.TypedChoiceField(
        label=etiqueta,
        choices=[("True", "Sí"), ("False", "No")],
        coerce=lambda valor: valor == "True",
        widget=forms.RadioSelect,
        error_messages={"required": mensaje, "invalid_choice": mensaje},
    )


def _numero(etiqueta, maximo, mensaje):
    rango = f"Indicá un número entre 0 y {maximo}"
    return forms.IntegerField(
        label=etiqueta,
        min_value=0,
        max_value=maximo,
        error_messages={
            "required": mensaje,
            "invalid": rango,
            "min_value": rango,
            "max_value": rango,
        },
    )


class DatosHogarForm(forms.ModelForm):
    """Datos del hogar (CU-03): se guardan en el domicilio de la persona."""

    tipo_vivienda = forms.ChoiceField(
        label="Tipo de vivienda",
        choices=[("", "Elegí una opción"), *TipoVivienda.choices],
        error_messages={
            "required": MENSAJE_HOGAR_VIVIENDA,
            "invalid_choice": MENSAJE_HOGAR_VIVIENDA,
        },
    )
    tiene_patio = _si_no("¿Tiene patio?", MENSAJE_HOGAR_PATIO)
    convivientes = _numero("Personas con las que vivís", 20, MENSAJE_HOGAR_CONVIVIENTES)
    hay_ninos = _si_no("¿Hay niños en tu hogar?", MENSAJE_HOGAR_NINOS)
    mascotas_propias = _numero("Mascotas propias", 30, MENSAJE_HOGAR_MASCOTAS)

    class Meta:
        model = Domicilio
        fields = CAMPOS_HOGAR


class PerfilAdoptanteForm(forms.Form):
    """Experiencia previa con animales.

    La obligatoriedad la decide el servicio, así el aviso lista a la vez todo lo que falta.
    """

    experiencia_previa = forms.CharField(
        label="Experiencia previa con animales",
        required=False,
        max_length=servicios.MAX_EXPERIENCIA_PREVIA,
        widget=forms.Textarea,
        error_messages={"max_length": servicios.MENSAJE_EXPERIENCIA_LARGA},
    )


class NombreUsuarioForm(forms.Form):
    """Cambio del nombre de usuario desde el perfil (CU-03)."""

    nombre_usuario = forms.CharField(
        label="Nombre de usuario",
        max_length=150,
        validators=[NoOfensivo(MENSAJE_NOMBRE_OFENSIVO)],
    )

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario

    def clean_nombre_usuario(self):
        nombre = self.cleaned_data["nombre_usuario"]
        otros = Usuario.objects.exclude(pk=self.usuario.pk)
        if otros.filter(nombre_usuario__iexact=nombre).exists():
            raise ValidationError(MENSAJE_NOMBRE_USADO, code="nombre_usado")
        return nombre

    def save(self):
        anterior = self.usuario.nombre_usuario
        self.usuario.nombre_usuario = self.cleaned_data["nombre_usuario"]
        try:
            with transaction.atomic():
                self.usuario.save(update_fields=["nombre_usuario"])
        except IntegrityError as error:
            # Otra persona tomó el nombre justo ahora: la base de datos lo impide.
            self.usuario.nombre_usuario = anterior
            raise ValidationError(MENSAJE_NOMBRE_USADO, code="nombre_usado") from error
        return self.usuario


class CambioContrasenaForm(forms.Form):
    """Cambio de contraseña desde el perfil (CU-03, extensiones 4B y 4C).

    Pide la contraseña actual. Las reglas de la nueva son las del registro.
    """

    old_password = forms.CharField(
        label="Contraseña actual", strip=False, widget=forms.PasswordInput
    )
    new_password1 = forms.CharField(
        label="Contraseña nueva", strip=False, widget=forms.PasswordInput
    )
    new_password2 = forms.CharField(
        label="Confirmar contraseña nueva", strip=False, widget=forms.PasswordInput
    )

    def __init__(self, usuario, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario

    def clean_old_password(self):
        clave = self.cleaned_data["old_password"]
        if not self.usuario.check_password(clave):
            raise ValidationError(MENSAJE_CLAVE_ACTUAL_INCORRECTA, code="password_incorrect")
        return clave

    def clean_new_password1(self):
        clave = self.cleaned_data["new_password1"]
        try:
            validate_password(clave, self.usuario)
        except ValidationError as error:
            mensajes = []
            for detalle in error.error_list:
                if detalle.code == "password_too_short":
                    mensajes.append(MENSAJE_CLAVE_CORTA)
                else:
                    mensajes.extend(detalle.messages)
            raise ValidationError(mensajes) from error
        return clave

    def clean(self):
        datos = super().clean()
        clave1, clave2 = datos.get("new_password1"), datos.get("new_password2")
        if clave1 and clave2 and clave1 != clave2:
            self.add_error("new_password2", MENSAJE_CLAVES_DISTINTAS)
        return datos

    def save(self):
        self.usuario.set_password(self.cleaned_data["new_password1"])
        self.usuario.save(update_fields=["password"])
        return self.usuario


class CambioCorreoForm(forms.Form):
    """Pide el correo nuevo desde el perfil.

    Las reglas (en uso, suspendido, igual al actual) las aplica el servicio.
    """

    email = forms.EmailField(label="Correo electrónico nuevo")


MENSAJE_SANCION_TIPO = "Elegí el tipo de suspensión"
MENSAJE_SANCION_MOTIVO = "El motivo es obligatorio"
MAX_MOTIVO_SANCION = 1000


class SuspenderCuentaForm(forms.Form):
    """Tipo y motivo de la suspensión que aplica un moderador.

    Las reglas (quién puede sancionar a quién, sanción ya vigente) las aplica el servicio.
    """

    tipo = forms.ChoiceField(
        choices=Sancion.Tipo.choices,
        error_messages={"required": MENSAJE_SANCION_TIPO, "invalid_choice": MENSAJE_SANCION_TIPO},
    )
    motivo = forms.CharField(
        max_length=MAX_MOTIVO_SANCION, error_messages={"required": MENSAJE_SANCION_MOTIVO}
    )


class FiltroUsuariosForm(forms.Form):
    """Filtros del listado de usuarios del panel. Todos son opcionales."""

    q = forms.CharField(label="Correo o nombre de usuario", required=False, max_length=150)
    rol = forms.ChoiceField(
        label="Rol", required=False, choices=[("", "Todos los roles"), *Rol.choices]
    )
    estado = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[
            ("", "Todos los estados"),
            (EstadoCuenta.ACTIVA, EstadoCuenta.ACTIVA.label),
            (EstadoCuenta.PENDIENTE, EstadoCuenta.PENDIENTE.label),
        ],
    )
    hogar = forms.BooleanField(label="Solo hogares de tránsito", required=False)
    suspendidas = forms.BooleanField(label="Solo cuentas suspendidas", required=False)
