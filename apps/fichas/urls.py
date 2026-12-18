from django.urls import path

from . import views

app_name = "fichas"

urlpatterns = [
    path("", views.mis_fichas, name="mis_fichas"),
    path("nueva/", views.ficha_nueva, name="nueva"),
    path("<int:pk>/", views.ficha_detalle, name="detalle"),
    path("<int:pk>/editar/", views.ficha_editar, name="editar"),
    path("<int:pk>/baja/", views.ficha_baja, name="baja"),
    path("<int:pk>/devolver/", views.ficha_devolver, name="devolver"),
    path("<int:pk>/quedarme/", views.ficha_quedarse, name="quedarme"),
    path("<int:pk>/ofrecer/", views.ficha_ofrecer, name="ofrecer"),
    path("<int:pk>/retirar-adopcion/", views.ficha_retirar_adopcion, name="retirar_adopcion"),
]
