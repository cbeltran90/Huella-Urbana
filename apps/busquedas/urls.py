from django.urls import path

from . import views

app_name = "busquedas"

urlpatterns = [
    path("", views.mis_busquedas, name="mis_busquedas"),
    path("nueva/", views.publicar, name="publicar"),
    path("<int:pk>/eliminar/", views.eliminar, name="eliminar"),
]
