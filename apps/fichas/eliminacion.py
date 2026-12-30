"""Pasos de la eliminación de una cuenta que son de fichas."""

from apps.cuentas.eliminacion import al_eliminar_cuenta

from . import servicios
from .models import FichaAnimal
from .permisos import tiene_historial


@al_eliminar_cuenta
def limpiar_fichas(usuario):
    """Borra sus fichas registradas sin historial y le quita su contacto a las demás.

    Al borrar una ficha se borran sus fotografías (y los archivos). Las fichas con historial de
    tránsito o adopción (aunque se haya devuelto) se conservan: la base no deja borrarlas y son
    registros de otras personas (informe 1.2). La cuenta queda como "eliminada" y esas fichas lo
    muestran como "usuario eliminado". Las fichas en el circuito no llegan hasta acá: impiden
    eliminar la cuenta.
    """
    propias = FichaAnimal.objects.filter(responsable=usuario, estado=FichaAnimal.Estado.REGISTRADO)
    for ficha in propias:
        if not tiene_historial(ficha):
            servicios.dar_de_baja(ficha)
    FichaAnimal.objects.filter(cuidador=usuario).update(cuidador=None, cuidador_contacto="")
