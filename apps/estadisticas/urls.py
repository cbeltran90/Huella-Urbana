from django.urls import path

from . import views

app_name = "estadisticas"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("fichas/", views.fichas, name="fichas"),
]
