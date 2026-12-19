"""Búsqueda de cuentas e historial de sanciones para la sección de moderación."""

from django.db.models import Exists, OuterRef, Q

from .models import EstadoCuenta, Rol, Sancion, Usuario, normalizar_email

LIMITE_RESULTADOS = 50


def puede_moderar(usuario):
    """Moderadores y administradores."""
    return usuario.is_authenticated and usuario.rol in (Rol.MODERADOR, Rol.ADMINISTRADOR)


def puede_sancionar(actor, cuenta):
    """Nadie se sanciona a sí mismo y a un administrador solo lo sanciona otro administrador.

    Vale igual para levantar la suspensión.
    """
    if cuenta.pk == actor.pk:
        return False
    return cuenta.rol != Rol.ADMINISTRADOR or actor.rol == Rol.ADMINISTRADOR


def cuentas_moderables():
    """Todas las cuentas menos las eliminadas, que quedan anonimizadas."""
    return Usuario.objects.exclude(estado_cuenta=EstadoCuenta.ELIMINADA)


def buscar_usuarios(texto):
    """Cuentas cuyo correo o nombre de usuario contiene el texto, marcadas si están suspendidas.

    Sin texto no devuelve nada.
    """
    texto = (texto or "").strip()
    if not texto:
        return Usuario.objects.none()
    vigente = Sancion.objects.vigentes().filter(usuario=OuterRef("pk"))
    return (
        cuentas_moderables()
        .filter(Q(email__icontains=normalizar_email(texto)) | Q(nombre_usuario__icontains=texto))
        .annotate(suspendida=Exists(vigente))
        .order_by("nombre_usuario")
    )


def historial(usuario):
    """Las sanciones de la cuenta y las de cuentas anteriores con el mismo correo."""
    return (
        Sancion.objects.filter(Q(usuario=usuario) | Q(email_hash=usuario.email_hash))
        .select_related("usuario", "aplicada_por", "revocada_por")
        .order_by("-inicio")
    )
