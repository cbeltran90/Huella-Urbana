"""Pasa a adopción las fichas sin responsable cuyo plazo venció."""

from django.core.management.base import BaseCommand

from apps.fichas.ausencia import procesar_ausencias


class Command(BaseCommand):
    help = "Pasa a adopción las fichas sin responsable con el plazo vencido (corre a diario)."

    def handle(self, *args, **opciones):
        resultado = procesar_ausencias()
        self.stdout.write(
            f"Fichas pasadas a adopción: {resultado.declaradas} · "
            f"Sin procesar: {len(resultado.omitidas)} · Con error: {len(resultado.fallidas)}"
        )
        for ficha_id, motivo in resultado.omitidas:
            self.stdout.write(f"  Ficha {ficha_id} sin procesar: {motivo}")
        for ficha_id in resultado.fallidas:
            self.stderr.write(f"  Ficha {ficha_id}: error inesperado (ver el registro).")
