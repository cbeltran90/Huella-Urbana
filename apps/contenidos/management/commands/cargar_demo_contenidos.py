"""Datos de prueba de los contenidos oficiales: la cuenta de Zoonosis y sus caniles.

Se puede correr las veces que haga falta: si la cuenta o el estado ya existen, no los toca.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.contenidos import caniles
from apps.cuentas.models import EstadoCuenta

EMAIL = "zoonosis@demo.huella.test"


class Command(BaseCommand):
    help = "Carga la cuenta de Zoonosis y el estado de sus caniles."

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
        if caniles.estado_actual() is None:
            caniles.actualizar(zoonosis, animales_en_adopcion=12, capacidad_recibir=3)
        self.stdout.write(f"Zoonosis, que actualiza los caniles: {EMAIL}")
