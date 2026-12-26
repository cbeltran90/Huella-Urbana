from .models import Adopcion


def tiene_adopcion_registrada(ficha):
    """True si la ficha es la de un animal adoptado: tiene una adopción que no se devolvió."""
    return Adopcion.objects.filter(ficha=ficha, devolucion__isnull=True).exists()
