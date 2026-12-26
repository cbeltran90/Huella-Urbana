"""Datos de prueba de las estadísticas: una organización que las consulta y publicaciones viejas.

Las publicaciones viejas también alimentan el mapa de calor. Se puede correr las veces que haga
falta: lo que ya existe no se toca.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.core.datos_prueba.historico import cargar_historico
from apps.cuentas.models import EstadoCuenta

EMAIL = "refugio@demo.huella.test"


class Command(BaseCommand):
    help = "Carga una organización que consulta las estadísticas y publicaciones viejas."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="demo-huella-2026")

    def handle(self, *args, password, **opciones):
        modelo = get_user_model()
        refugio = modelo.objects.filter(email=EMAIL).first()
        if refugio is None:
            refugio = modelo.objects.create_user(
                EMAIL,
                "refugio_demo",
                password,
                estado_cuenta=EstadoCuenta.ACTIVA,
                es_organizacion=True,
            )
        cargar_historico(refugio)
        self.stdout.write(f"Organización que consulta las estadísticas: {EMAIL}")
