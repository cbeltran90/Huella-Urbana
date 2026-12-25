from django.urls import path

from . import views

app_name = "imagenes"

urlpatterns = [
    path("privada/<int:pk>/", views.privada, name="privada"),
]
