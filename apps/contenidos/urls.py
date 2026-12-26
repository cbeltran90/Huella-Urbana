from django.urls import path

from . import views

app_name = "contenidos"

urlpatterns = [
    path("caniles/", views.ver_caniles, name="caniles"),
    path("caniles/actualizar/", views.actualizar_caniles, name="actualizar_caniles"),
    path("contactos/", views.ver_contactos, name="contactos"),
    path("contactos/<int:pk>/", views.ver_contacto, name="contacto"),
]
