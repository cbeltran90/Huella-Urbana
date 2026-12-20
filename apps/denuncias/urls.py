from django.urls import path

from . import views

app_name = "denuncias"

urlpatterns = [
    path("nueva/", views.denunciar, name="denunciar"),
    path("<int:pk>/", views.detalle, name="detalle"),
]
