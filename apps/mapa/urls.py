from django.urls import path

from . import views

app_name = "mapa"

urlpatterns = [
    path("", views.mapa, name="mapa"),
    path("datos/", views.datos, name="datos"),
    path("calor/", views.calor, name="calor"),
    path("resumen/<int:pk>/", views.resumen, name="resumen"),
    path("comederos/<int:pk>/", views.comedero, name="comedero"),
]
