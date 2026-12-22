from django.urls import path

from apps.cuentas import vistas_moderacion as cuentas
from apps.imagenes import views as imagenes

from . import views

app_name = "panel"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("usuarios/", cuentas.usuarios, name="usuarios"),
    path("usuarios/<int:pk>/", cuentas.usuario, name="usuario"),
    path("usuarios/<int:pk>/suspender/", cuentas.suspender, name="suspender"),
    path("usuarios/<int:pk>/levantar/", cuentas.levantar, name="levantar"),
    path("sanciones/", cuentas.sanciones, name="sanciones"),
    path("fichas-suspendidas/", cuentas.fichas_suspendidas, name="fichas_suspendidas"),
    path("imagenes/", imagenes.revision, name="imagenes"),
    path("imagenes/<int:pk>/", imagenes.resolver, name="resolver_imagen"),
]
