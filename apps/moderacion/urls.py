from django.urls import path

from . import views

app_name = "moderacion"

urlpatterns = [
    path("reportar/<int:pk>/", views.reportar_publicacion, name="reportar"),
    path("reportes/", views.cola, name="cola"),
    path("reportes/<int:pk>/", views.reporte, name="reporte"),
    path("fusiones/", views.fusiones, name="fusiones"),
    path("fusiones/<int:pk>/", views.fusion, name="fusion"),
]
