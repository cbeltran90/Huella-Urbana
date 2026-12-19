from django.urls import path

from . import views

app_name = "imagenes"

urlpatterns = [
    path("revision/", views.revision, name="revision"),
    path("revision/<int:pk>/", views.resolver, name="resolver"),
]
