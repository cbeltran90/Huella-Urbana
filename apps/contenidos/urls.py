from django.urls import path

from . import views

app_name = "contenidos"

urlpatterns = [
    path("caniles/", views.ver_caniles, name="caniles"),
    path("caniles/actualizar/", views.actualizar_caniles, name="actualizar_caniles"),
    path("contactos/", views.ver_contactos, name="contactos"),
    path("contactos/<int:pk>/", views.ver_contacto, name="contacto"),
    path("contactos/nuevo/", views.editar_contacto, name="nuevo_contacto"),
    path("contactos/<int:pk>/editar/", views.editar_contacto, name="editar_contacto"),
    path("contactos/<int:pk>/eliminar/", views.eliminar_contacto, name="eliminar_contacto"),
    path("novedades/", views.ver_novedades, name="novedades"),
    path("novedades/publicar/", views.publicar_novedad, name="publicar_novedad"),
    path("alertas/emitir/", views.emitir_alerta, name="emitir_alerta"),
    path("alertas/<int:pk>/finalizar/", views.finalizar_alerta, name="finalizar_alerta"),
    path("novedades/<int:pk>/", views.ver_novedad, name="novedad"),
    path("novedades/<int:pk>/agendar/", views.agendar, name="agendar"),
]
