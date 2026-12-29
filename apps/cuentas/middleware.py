"""Control general de las cuentas suspendidas con la sesión abierta (informe 2.16)."""

from . import servicios
from .decoradores import pagina_de_suspension


class CerrarSesionSuspendida:
    """Una cuenta suspendida no puede usar el sistema con su sesión (CU-02, extensión 4B).

    Si la suspendieron con la sesión abierta, en su próximo pedido, sea a la página que sea, se
    le cierra la sesión y ve la suspensión. Después sigue como cualquier visitante. Así ninguna
    página tiene que acordarse de revisarlo. A un visitante no se le consulta nada.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        sancion = servicios.sancion_vigente(request.user)
        if sancion is not None:
            return pagina_de_suspension(request, sancion)
        return self.get_response(request)
