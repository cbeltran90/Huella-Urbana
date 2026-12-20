"""Crear una denuncia de maltrato y preparar el mensaje para el CAV."""

from django.db import transaction
from django.utils import timezone

from apps.fichas.permisos import es_moderador
from apps.imagenes.servicios import registrar_fotografia

from .models import DenunciaMaltrato


@transaction.atomic
def crear_denuncia(usuario, *, descripcion, punto, archivos):
    """Guarda la denuncia como no enviada, con sus fotos recodificadas (sin verificarlas).

    Lanza ImagenInvalida si alguna foto no sirve; en ese caso no queda nada guardado.
    """
    denuncia = DenunciaMaltrato.objects.create(
        usuario=usuario, descripcion=descripcion.strip(), ubicacion=punto
    )
    for archivo in archivos:
        foto = registrar_fotografia(archivo=archivo, autor=usuario, verificar=False)
        foto.denuncia = denuncia
        foto.save(update_fields=["denuncia"])
    return denuncia


def puede_ver(usuario, denuncia):
    """Su autor, los moderadores y los administradores."""
    if not usuario.is_authenticated:
        return False
    return denuncia.usuario_id == usuario.pk or es_moderador(usuario)


def texto_para_el_cav(denuncia):
    """El mensaje que se precarga en WhatsApp o se copia al formulario del CAV."""
    fecha = timezone.localtime(denuncia.fecha)
    partes = [f"Denuncia de maltrato animal ({fecha:%d/%m/%Y})"]
    punto = denuncia.ubicacion
    if punto is not None:
        partes.append(
            f"Ubicación: https://www.openstreetmap.org/?mlat={punto.y:.6f}&mlon={punto.x:.6f}"
            f"#map=18/{punto.y:.6f}/{punto.x:.6f}"
        )
    if denuncia.descripcion:
        partes.append(denuncia.descripcion)
    return ". ".join(partes)
