from django.urls import path

from . import views

app_name = "moderacion"

urlpatterns = [
    path("reportar/<int:pk>/", views.reportar_publicacion, name="reportar"),
]
