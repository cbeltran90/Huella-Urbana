from django.urls import path

from . import views

app_name = "notificaciones"

urlpatterns = [
    path("", views.mis_avisos, name="mis_avisos"),
    path("<int:pk>/abrir/", views.abrir, name="abrir"),
    path("preferencias/", views.preferencias, name="preferencias"),
]
