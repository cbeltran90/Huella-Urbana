from django.urls import path

from . import views

app_name = "denuncias"

urlpatterns = [
    path("", views.mis_denuncias, name="mis_denuncias"),
    path("nueva/", views.denunciar, name="denunciar"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/canal/", views.elegir_canal, name="elegir_canal"),
    path("<int:pk>/envio/", views.declarar_envio, name="declarar_envio"),
]
