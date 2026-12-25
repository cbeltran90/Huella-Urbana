"""Crear una denuncia de maltrato y preparar el mensaje para el CAV."""

from django.db import transaction
from django.utils import timezone

from apps.fichas.permisos import es_moderador
from apps.imagenes.servicios import registrar_fotografia

from . import canales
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
        foto = registrar_fotografia(archivo=archivo, autor=usuario, verificar=False, privada=True)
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


def elegir_canal(denuncia, canal):
    """Guarda el canal que eligió el autor y devuelve la dirección para abrirlo.

    Devuelve None (y no guarda nada) si el canal no existe o no está disponible porque falta
    cargar su dato en los parámetros del admin. Si elige otro después, queda el último.
    """
    if canal == DenunciaMaltrato.Canal.WHATSAPP:
        destino = canales.enlace_whatsapp(texto_para_el_cav(denuncia))
    elif canal == DenunciaMaltrato.Canal.FORMULARIO:
        destino = canales.enlace_formulario()
    else:
        return None
    if destino is None:
        return None
    if denuncia.canal != canal:
        denuncia.canal = canal
        denuncia.save(update_fields=["canal"])
    return destino


def declarar_envio(denuncia, codigo=""):
    """El autor declara que la envió al CAV y, si lo tiene, carga el código de seguimiento.

    Sirve también para agregar o corregir el código después: la marca de enviada no se
    deshace y un código vacío no borra el que ya había. Devuelve la denuncia.
    """
    codigo = (codigo or "").strip()
    campos = []
    if not denuncia.envio_declarado:
        denuncia.envio_declarado = True
        campos.append("envio_declarado")
    if codigo and codigo != denuncia.codigo_seguimiento:
        denuncia.codigo_seguimiento = codigo
        campos.append("codigo_seguimiento")
    if campos:
        denuncia.save(update_fields=campos)
    return denuncia
