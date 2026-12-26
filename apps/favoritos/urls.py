from django.urls import path

from . import views

app_name = "favoritos"

urlpatterns = [
    path("", views.mis_favoritas, name="mis_favoritas"),
    path("<int:ficha_pk>/marcar/", views.marcar, name="marcar"),
    path("<int:ficha_pk>/desmarcar/", views.desmarcar, name="desmarcar"),
]
