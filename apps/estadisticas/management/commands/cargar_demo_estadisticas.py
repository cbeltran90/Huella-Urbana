"""Datos de prueba de las estadísticas: una organización que las consulta.

Los indicadores salen de las publicaciones de los demás comandos de la demo. Se puede correr las
veces que haga falta: si la cuenta ya existe, no la toca.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.cuentas.models import EstadoCuenta

EMAIL = "refugio@demo.huella.test"


class Command(BaseCommand):
    help = "Carga una organización para consultar las estadísticas."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="demo-huella-2026")

    def handle(self, *args, password, **opciones):
        modelo = get_user_model()
        if not modelo.objects.filter(email=EMAIL).exists():
            modelo.objects.create_user(
                EMAIL,
                "refugio_demo",
                password,
                estado_cuenta=EstadoCuenta.ACTIVA,
                es_organizacion=True,
            )
        self.stdout.write(f"Organización que consulta las estadísticas: {EMAIL}")
