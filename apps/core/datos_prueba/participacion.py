"""Lo que se suma a las personas y las mascotas: contenidos, comederos, favoritos y búsquedas."""

from django.db import transaction

from apps.busquedas.models import BusquedaGuardada
from apps.contenidos.datos_demo import cargar_contenidos
from apps.favoritos import servicios as favoritos
from apps.fichas.models import FichaAnimal
from apps.mapa.datos_demo import cargar_comederos

from .historico import cargar_historico


@transaction.atomic
def cargar_participacion(u):
    """ "u" es {clave: usuario} de cargar_personas. Lo que ya existe no se toca."""
    cargar_contenidos(u["zoonosis"])
    cargar_comederos()
    cargar_historico(u["refugio"])
    # Nicolás busca un gato chico y Julieta sigue a Rocky, que está en lo de Lucía.
    BusquedaGuardada.objects.get_or_create(
        usuario=u["nicolas"], especie="gato", tamano="pequeno", color=""
    )
    rocky = FichaAnimal.objects.filter(nombre="Rocky").first()
    if rocky is not None and favoritos.puede_marcar(u["julieta"], rocky):
        favoritos.marcar(u["julieta"], rocky)
