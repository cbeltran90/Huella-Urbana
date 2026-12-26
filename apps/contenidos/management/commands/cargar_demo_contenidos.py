"""Datos de prueba de los contenidos oficiales: la cuenta de Zoonosis, sus caniles y el
directorio de contactos.

Se puede correr las veces que haga falta: lo que ya existe no se toca.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.contenidos import caniles
from apps.contenidos.models import ContactoUtil
from apps.cuentas.models import EstadoCuenta

EMAIL = "zoonosis@demo.huella.test"

# Los teléfonos son inventados.
CONTACTOS = [
    {
        "nombre": "Zoonosis Ushuaia",
        "tipo": ContactoUtil.Tipo.ZOONOSIS,
        "url": "https://www.ushuaia.gob.ar/zoonosis",
        "telefono": "2901 555001",
    },
    {
        "nombre": "Veterinaria Demo",
        "tipo": ContactoUtil.Tipo.VETERINARIA,
        "telefono": "2901 555002",
        "whatsapp": "2901 555003",
    },
    {
        "nombre": "Veterinaria de Guardia Demo",
        "tipo": ContactoUtil.Tipo.VETERINARIA,
        "telefono": "2901 555004",
    },
    {
        "nombre": "Refugio Demo",
        "tipo": ContactoUtil.Tipo.REFUGIO,
        "whatsapp": "2901 555005",
    },
]


class Command(BaseCommand):
    help = "Carga la cuenta de Zoonosis, sus caniles y el directorio de contactos."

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
        for contacto in CONTACTOS:
            ContactoUtil.objects.get_or_create(nombre=contacto["nombre"], defaults=contacto)
        self.stdout.write(f"Zoonosis, que actualiza los caniles: {EMAIL}")
