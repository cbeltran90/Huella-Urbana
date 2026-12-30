"""Tareas programadas: qué comandos corre el servicio "cron" y cuándo.

Para sumar una tarea, agregá el nombre del comando de Django a la lista que corresponda. Cada
comando tiene que poder correrse más de una vez sin duplicar nada: si el contenedor se reinicia,
una tarea puede repetirse; si está apagado a la hora de las diarias, ese día no corren.
"""

from datetime import time

# Se ejecutan en cada ciclo, una vez por minuto.
CADA_MINUTO = [
    "enviar_notificaciones",
]

# Se ejecutan una vez por día, dentro de la franja que empieza a HORA_DIARIAS (hora de Ushuaia).
DIARIAS = [
    "procesar_ausencias",
    "procesar_vencimientos_transito",
    "borrar_notificaciones_viejas",
]

HORA_DIARIAS = time(3, 0)
MINUTOS_DE_FRANJA = 30


def en_franja_diaria(ahora):
    """True si la hora local de 'ahora' cae en la franja de las tareas diarias."""
    inicio = HORA_DIARIAS.hour * 60 + HORA_DIARIAS.minute
    minuto = ahora.hour * 60 + ahora.minute
    return inicio <= minuto < inicio + MINUTOS_DE_FRANJA


def tareas_a_correr(ahora, ultima_diaria):
    """Los comandos que tocan en este ciclo y la fecha de la última corrida de las diarias.

    'ahora' es la fecha y hora local; 'ultima_diaria', la fecha en que corrieron las diarias
    por última vez (None si todavía no corrieron desde que arrancó el proceso). Las diarias
    corren una sola vez por día, dentro de la franja.
    """
    nombres = list(CADA_MINUTO)
    hoy = ahora.date()
    if DIARIAS and en_franja_diaria(ahora) and ultima_diaria != hoy:
        nombres.extend(DIARIAS)
        ultima_diaria = hoy
    return nombres, ultima_diaria
