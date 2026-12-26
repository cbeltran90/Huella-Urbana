"""Datos de prueba de los contenidos oficiales: la cuenta de Zoonosis, sus caniles, el
directorio de contactos, una novedad, un evento y una alerta.

Se puede correr las veces que haga falta: lo que ya existe no se toca.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.contenidos.datos_demo import cargar_contenidos
from apps.cuentas.models import EstadoCuenta

EMAIL = "zoonosis@demo.huella.test"


class Command(BaseCommand):
    help = "Carga la cuenta de Zoonosis, sus caniles, el directorio y las novedades."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="demo-huella-2026")

    @transaction.atomic
    def handle(self, *args, password, **opciones):
        modelo = get_user_model()
        zoonosis = modelo.objects.filter(email=EMAIL).first()
        if zoonosis is None:
            zoonosis = modelo.objects.create_user(
                EMAIL,
                "zoonosis_demo",
                password,
                estado_cuenta=EstadoCuenta.ACTIVA,
                es_organizacion=True,
                es_zoonosis=True,
            )
        cargar_contenidos(zoonosis)
        self.stdout.write(f"Zoonosis, que actualiza los caniles: {EMAIL}")
