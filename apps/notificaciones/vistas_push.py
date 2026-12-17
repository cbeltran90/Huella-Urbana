"""El navegador registra o quita el dispositivo para recibir push."""

import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST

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
