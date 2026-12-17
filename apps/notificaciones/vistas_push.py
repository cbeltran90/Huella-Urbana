"""Lo que el navegador necesita para recibir push: service worker, manifiesto y suscripción."""

import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.http import require_GET, require_POST

from .suscripciones import SuscripcionInvalida, quitar_suscripcion, registrar_suscripcion


def _leer_json(request):
    """El cuerpo del pedido como JSON, o None si no se puede leer."""
    try:
        return json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return None


@login_required
@require_POST
def suscribir(request):
    """Registra este dispositivo para la cuenta con sesión iniciada."""
    try:
        registrar_suscripcion(request.user, _leer_json(request))
    except SuscripcionInvalida as error:
        return JsonResponse({"error": str(error)}, status=400)
    return JsonResponse({"ok": True}, status=201)


@login_required
@require_POST
def desuscribir(request):
    """Quita este dispositivo, si era de la cuenta. Responde bien aunque no estuviera."""
    datos = _leer_json(request)
    endpoint = datos.get("endpoint") if isinstance(datos, dict) else None
    if isinstance(endpoint, str):
        quitar_suscripcion(request.user, endpoint)
    return JsonResponse({"ok": True})


@require_GET
def service_worker(request):
    """El service worker, servido desde la raíz para que controle todo el sitio."""
    respuesta = render(request, "notificaciones/sw.js", content_type="application/javascript")
    # El navegador lo revisa en cada visita: así toma los cambios apenas se publican.
    respuesta["Cache-Control"] = "no-cache"
    return respuesta


@require_GET
def manifiesto(request):
    """Manifiesto de la aplicación: iOS lo pide para instalarla y recibir push (CU-49, 5B)."""
    datos = {
        "name": "Huella Urbana",
        "short_name": "Huella Urbana",
        "lang": "es",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#f3f5f4",
        "theme_color": "#2e6b4e",
        "icons": [
            {"src": static("img/icon-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("img/icon-512.png"), "sizes": "512x512", "type": "image/png"},
        ],
    }
    return JsonResponse(
        datos,
        content_type="application/manifest+json",
        json_dumps_params={"ensure_ascii": False},
    )
