"""Ejecuta las tareas programadas una vez por minuto. Es el proceso del servicio "cron"."""

import logging
import time

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from django.utils import timezone

from apps.core import tareas

logger = logging.getLogger(__name__)

SEGUNDOS_POR_CICLO = 60


class Command(BaseCommand):
    help = (
        "Ejecuta las tareas programadas (apps/core/tareas.py): las de cada minuto y, una vez "
        "por día, las diarias. No termina nunca, salvo con --una-vez."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--una-vez",
            action="store_true",
            help="Corre un solo ciclo y termina (para probar a mano).",
        )
        parser.add_argument(
            "--diarias",
            action="store_true",
            help="Con --una-vez, corre también las tareas diarias, sin importar la hora.",
        )

    def handle(self, *args, una_vez, diarias, **opciones):
        if diarias and not una_vez:
            raise CommandError("--diarias solo se puede usar junto con --una-vez.")
        if una_vez:
            nombres = list(tareas.CADA_MINUTO)
            if diarias:
                nombres.extend(tareas.DIARIAS)
            self._correr_todas(nombres)
            return
        self.stdout.write("Tareas programadas en marcha.")
        ultima_diaria = None
        while True:
            inicio = time.monotonic()
            nombres, ultima_diaria = tareas.tareas_a_correr(timezone.localtime(), ultima_diaria)
            self._correr_todas(nombres)
            # Un proceso que vive días no debe quedarse con conexiones viejas a la base.
            close_old_connections()
            time.sleep(max(1, SEGUNDOS_POR_CICLO - (time.monotonic() - inicio)))

    def _correr_todas(self, nombres):
        for nombre in nombres:
            self._correr(nombre)

    def _correr(self, nombre):
        """Corre una tarea; si falla, lo registra y sigue con las demás."""
        try:
            call_command(nombre, stdout=self.stdout, stderr=self.stderr)
        except Exception:
            logger.exception("Falló la tarea programada %s", nombre)
            self.stderr.write(f"Falló la tarea programada {nombre}.")
