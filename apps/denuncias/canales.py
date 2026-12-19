"""Canales oficiales del CAV para derivar denuncias y avistamientos.

No hay integración con el CAV: la persona envía desde su dispositivo, por WhatsApp con el
mensaje precargado o por el formulario web del organismo. Los datos son parámetros del panel.
"""

from urllib.parse import quote

from constance import config


def enlace_whatsapp(texto):
    """El enlace que abre WhatsApp con el CAV y el mensaje ya escrito; None sin número cargado."""
    numero = (config.CAV_WHATSAPP or "").strip()
    if not numero:
        return None
    enlace = f"https://wa.me/{numero}"
    if texto:
        enlace += f"?text={quote(texto, safe='')}"
    return enlace


def enlace_formulario():
    """La dirección del formulario web del CAV; None si no está cargada."""
    return (config.CAV_FORMULARIO_URL or "").strip() or None
