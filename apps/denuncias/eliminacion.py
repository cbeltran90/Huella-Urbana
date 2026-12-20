"""Cuando se elimina una cuenta, sus denuncias quedan solo con la fecha, el canal y el envío."""

from apps.cuentas.eliminacion import al_eliminar_cuenta
from apps.imagenes.models import Fotografia

from .models import DenunciaMaltrato


@al_eliminar_cuenta
def vaciar_denuncias(usuario):
    """Borra las fotos, la descripción, la ubicación y el código, y desvincula al autor.

    Se conservan la fecha, el canal y la declaración de envío, para el registro y las
    estadísticas.
    """
    denuncias = DenunciaMaltrato.objects.filter(usuario=usuario)
    # Una por una, para que también se borre el archivo de cada foto.
    for foto in Fotografia.objects.filter(denuncia__in=denuncias):
        foto.delete()
    denuncias.update(usuario=None, descripcion="", ubicacion=None, codigo_seguimiento="")
