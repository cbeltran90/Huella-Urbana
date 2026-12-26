from django.contrib import admin
from django.urls import include, path

from apps.notificaciones import vistas_push

urlpatterns = [
    path("admin/", admin.site.urls),
    # El service worker tiene que estar en la raíz para controlar todo el sitio.
    path("sw.js", vistas_push.service_worker, name="service_worker"),
    path("manifest.webmanifest", vistas_push.manifiesto, name="manifiesto"),
    path("cuentas/", include("apps.cuentas.urls")),
    path("fichas/", include("apps.fichas.urls")),
    path("publicaciones/", include("apps.publicaciones.urls")),
    path("moderacion/", include("apps.moderacion.urls")),
    path("panel/", include("apps.panel.urls")),
    path("denuncias/", include("apps.denuncias.urls")),
    path("imagenes/", include("apps.imagenes.urls")),
    path("contenidos/", include("apps.contenidos.urls")),
    path("", include("apps.core.urls")),
    path("transito/", include("apps.transito.urls")),
    path("adopcion/", include("apps.adopcion.urls")),
    path("busquedas/", include("apps.busquedas.urls")),
    path("favoritos/", include("apps.favoritos.urls")),
    path("avisos/", include("apps.notificaciones.urls")),
    path("mapa/", include("apps.mapa.urls")),
    path("estadisticas/", include("apps.estadisticas.urls")),
]
