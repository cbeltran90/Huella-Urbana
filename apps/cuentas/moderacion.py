"""Búsqueda de cuentas e historial de sanciones para el panel de moderación."""

from django.db.models import Exists, F, OuterRef, Q

from .models import EstadoCuenta, Rol, Sancion, Usuario, normalizar_email

LIMITE_RESULTADOS = 50


ROLES_MODERACION = (Rol.MODERADOR, Rol.ADMINISTRADOR)


def puede_moderar(usuario):
    """Moderadores y administradores. Es la única regla de «es moderador» del sistema.

    Sin usuario (None) o sin sesión, no.
    """
    return usuario is not None and usuario.is_authenticated and usuario.rol in ROLES_MODERACION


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


def buscar_usuarios(texto="", *, rol="", estado="", hogar=False, suspendidas=False):
    """Cuentas que coinciden con los filtros, marcadas si están suspendidas o son hogar.

    "texto" busca en el correo y en el nombre de usuario, sin importar mayúsculas. Sin ningún
    filtro devuelve todas (menos las eliminadas), por nombre.
    """
    from apps.transito.models import PerfilTransito

    vigente = Sancion.objects.vigentes().filter(usuario=OuterRef("pk"))
    perfil_activo = PerfilTransito.objects.filter(usuario=OuterRef("pk"), activo=True)
    cuentas = cuentas_moderables().annotate(
        suspendida=Exists(vigente), es_hogar=Exists(perfil_activo)
    )
    texto = (texto or "").strip()
    if texto:
        cuentas = cuentas.filter(
            Q(email__icontains=normalizar_email(texto)) | Q(nombre_usuario__icontains=texto)
        )
    if rol:
        cuentas = cuentas.filter(rol=rol)
    if estado:
        cuentas = cuentas.filter(estado_cuenta=estado)
    if hogar:
        cuentas = cuentas.filter(es_hogar=True)
    if suspendidas:
        cuentas = cuentas.filter(suspendida=True)
    return cuentas.order_by("nombre_usuario", "pk")


def historial(usuario):
    """Las sanciones de la cuenta y las de cuentas anteriores con el mismo correo."""
    return (
        Sancion.objects.filter(Q(usuario=usuario) | Q(email_hash=usuario.email_hash))
        .select_related("usuario", "aplicada_por", "revocada_por")
        .order_by("-inicio")
    )


def sanciones_vigentes():
    """Las sanciones que rigen hoy: primero las temporales que vencen antes, al final las
    permanentes. Incluye las de cuentas eliminadas, que siguen frenando un nuevo registro."""
    return (
        Sancion.objects.vigentes()
        .select_related("usuario", "aplicada_por")
        .order_by(F("fin").asc(nulls_last=True), "-inicio")
    )


def fichas_de_cuentas_suspendidas(cuenta=None):
    """Fichas en curso cuyo usuario a cargo está suspendido: mientras tanto decide un moderador.

    A cargo: el cuidador; si no hay, el responsable. Las fichas en "registrado" no se listan
    porque no tienen nada pendiente de decidir. Con "cuenta", solo las de esa cuenta.
    """
    from apps.fichas.models import FichaAnimal

    suspendidas = Sancion.objects.vigentes().filter(usuario__isnull=False)
    if cuenta is not None:
        suspendidas = suspendidas.filter(usuario=cuenta)
    ids = suspendidas.values("usuario_id")
    return (
        FichaAnimal.objects.exclude(estado=FichaAnimal.Estado.REGISTRADO)
        .filter(Q(cuidador__in=ids) | Q(cuidador__isnull=True, responsable__in=ids))
        .select_related("cuidador", "responsable")
        .order_by("pk")
    )
