"""Envía las notificaciones push pendientes. Lo ejecuta la tarea programada."""

from django.core.management.base import BaseCommand, CommandError

from apps.notificaciones.envio import TANDA, enviar_pendientes, push_configurado


class Command(BaseCommand):
    help = "Envía las notificaciones push pendientes. El cron lo ejecuta cada minuto."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limite",
            type=int,
            default=TANDA,
            help=f"Cuántas notificaciones procesar como máximo (por defecto {TANDA}).",
        )

    def handle(self, *args, limite, verbosity, **opciones):
        if limite < 1:
            raise CommandError("El límite tiene que ser mayor que 0.")
        if not push_configurado():
            self.stderr.write("Faltan las claves VAPID: no se envían notificaciones push.")
            return
        resultado = enviar_pendientes(limite=limite)
        procesadas = resultado.enviadas + resultado.descartadas + resultado.fallidas
        # Corre cada minuto: si no hubo nada, no ensucia el registro.
        if procesadas or resultado.suscripciones_borradas or verbosity >= 2:
            self.stdout.write(
                f"Enviadas: {resultado.enviadas} · Descartadas: {resultado.descartadas} · "
                f"Fallidas: {resultado.fallidas} · "
                f"Dispositivos borrados: {resultado.suscripciones_borradas}"
            )
