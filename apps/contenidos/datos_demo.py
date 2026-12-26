"""Contenidos oficiales de ejemplo, para los comandos que cargan datos de prueba."""

from datetime import timedelta

from django.utils import timezone

from . import caniles, novedades
from .models import ContactoUtil, ContenidoInformativo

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

FUENTE = "https://www.ushuaia.gob.ar/zoonosis"
NOVEDAD = {
    "tipo": ContenidoInformativo.Tipo.NOVEDAD,
    "titulo": "Vacunación antirrábica gratuita",
    "descripcion": "Novedad de ejemplo: vacunación para perros y gatos, sin turno previo.",
    "categoria": ContenidoInformativo.Categoria.SALUD,
    "organismo_emisor": "Zoonosis",
    "url_fuente": FUENTE,
}
EVENTO = {
    "tipo": ContenidoInformativo.Tipo.EVENTO,
    "titulo": "Jornada de adopción",
    "descripcion": "Evento de ejemplo: vení a conocer a las mascotas que buscan familia.",
    "categoria": ContenidoInformativo.Categoria.ADOPCION,
    "organismo_emisor": "Zoonosis",
    "url_fuente": FUENTE,
    "lugar_evento": "Plaza Malvinas",
}
DIAS_HASTA_EL_EVENTO = 10
ALERTA = {
    "titulo": "Desparasitá a tu perro",
    "descripcion": "Alerta de ejemplo: se recomienda desparasitar a los perros cada tres meses.",
    "organismo_emisor": "Zoonosis",
    "url_fuente": FUENTE,
}
DIAS_DE_VIGENCIA = 15


def cargar_contenidos(zoonosis):
    """Caniles, contactos, una novedad, un evento y una alerta. Lo que ya existe no se toca."""
    if caniles.estado_actual() is None:
        caniles.actualizar(zoonosis, animales_en_adopcion=12, capacidad_recibir=3)
    for contacto in CONTACTOS:
        ContactoUtil.objects.get_or_create(nombre=contacto["nombre"], defaults=contacto)
    if not novedades.alertas_vigentes().exists():
        hasta = timezone.localdate() + timedelta(days=DIAS_DE_VIGENCIA)
        novedades.emitir_alerta(zoonosis, **ALERTA, vigencia_hasta=hasta)
    if not novedades.listado().exists():
        novedades.publicar(zoonosis, **NOVEDAD)
        fecha = timezone.localtime() + timedelta(days=DIAS_HASTA_EL_EVENTO)
        fecha = fecha.replace(hour=16, minute=0, second=0, microsecond=0)
        novedades.publicar(zoonosis, **EVENTO, fecha_evento=fecha)
