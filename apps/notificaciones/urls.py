from django.urls import path

from . import views, vistas_push

app_name = "notificaciones"

urlpatterns = [
    path("", views.mis_avisos, name="mis_avisos"),
    path("<int:pk>/abrir/", views.abrir, name="abrir"),
    path("preferencias/", views.preferencias, name="preferencias"),
    path("push/suscribir/", vistas_push.suscribir, name="push_suscribir"),
    path("push/desuscribir/", vistas_push.desuscribir, name="push_desuscribir"),
]
