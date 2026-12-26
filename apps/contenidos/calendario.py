"""Agendar un evento: enlace a Google Calendar y archivo iCalendar (CU-36)."""

from datetime import UTC, timedelta
from urllib.parse import urlencode

# Un evento no lleva hora de fin: en la agenda ocupa una hora.
DURACION = timedelta(hours=1)
MAXIMO_POR_LINEA = 75  # bytes, según el formato iCalendar (RFC 5545)


def _fecha(momento):
    return momento.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def enlace_google(evento):
    """El enlace que abre Google Calendar con el evento ya completo."""
    inicio, fin = _fecha(evento.fecha_evento), _fecha(evento.fecha_evento + DURACION)
    datos = {
        "action": "TEMPLATE",
        "text": evento.titulo,
        "dates": f"{inicio}/{fin}",
        "location": evento.lugar_evento,
        "details": evento.url_fuente,
    }
    return f"https://calendar.google.com/calendar/render?{urlencode(datos)}"


def _texto(valor):
    """El valor con los caracteres especiales del formato escapados."""
    valor = valor.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return "\\n".join(valor.splitlines())


def _doblar(linea):
    """Parte una línea larga: las que siguen empiezan con un espacio."""
    partes, actual = [], ""
    for letra in linea:
        if len((actual + letra).encode()) > MAXIMO_POR_LINEA:
            partes.append(actual)
            actual = " "
        actual += letra
    return [*partes, actual]


def archivo_ics(evento):
    """El evento como archivo iCalendar, para cualquier aplicación de agenda."""
    lineas = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Huella Urbana//Eventos//ES",
        "BEGIN:VEVENT",
        f"UID:evento-{evento.pk}@huella-urbana",
        f"DTSTAMP:{_fecha(evento.fecha_publicacion)}",
        f"DTSTART:{_fecha(evento.fecha_evento)}",
        f"DTEND:{_fecha(evento.fecha_evento + DURACION)}",
        f"SUMMARY:{_texto(evento.titulo)}",
        f"LOCATION:{_texto(evento.lugar_evento)}",
        f"DESCRIPTION:{_texto(evento.descripcion)}",
        f"URL:{evento.url_fuente}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "".join(f"{parte}\r\n" for linea in lineas for parte in _doblar(linea))
