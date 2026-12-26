from django.urls import path

from apps.cuentas import vistas_moderacion as cuentas
from apps.denuncias import vistas_panel as denuncias
from apps.imagenes import views as imagenes
from apps.mapa import vistas_panel as mapa
from apps.moderacion import views as moderacion
from apps.publicaciones import views as publicaciones
from apps.publicaciones import vistas_panel as publicaciones_panel
from apps.transito import vistas_panel as transito

from . import views

app_name = "panel"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("reportes/", moderacion.cola, name="reportes"),
    path("reportes/<int:pk>/", moderacion.reporte, name="reporte"),
    path("fusiones/", moderacion.fusiones, name="fusiones"),
    path("fusiones/<int:pk>/", moderacion.fusion, name="fusion"),
    path("publicaciones/", publicaciones_panel.publicaciones, name="publicaciones"),
    path("silvestres/", publicaciones.silvestres, name="silvestres"),
    path("usuarios/", cuentas.usuarios, name="usuarios"),
    path("usuarios/<int:pk>/", cuentas.usuario, name="usuario"),
    path("usuarios/<int:pk>/suspender/", cuentas.suspender, name="suspender"),
    path("usuarios/<int:pk>/levantar/", cuentas.levantar, name="levantar"),
    path("sanciones/", cuentas.sanciones, name="sanciones"),
    path("fichas-suspendidas/", cuentas.fichas_suspendidas, name="fichas_suspendidas"),
    path("imagenes/", imagenes.revision, name="imagenes"),
    path("imagenes/<int:pk>/", imagenes.resolver, name="resolver_imagen"),
    path("hogares/", transito.hogares, name="hogares"),
    path("hogares/<int:pk>/", transito.hogar, name="hogar"),
    path("hogares/<int:pk>/retirar/", transito.retirar_rol, name="retirar_rol"),
    path("alojamientos/", transito.alojamientos, name="alojamientos"),
    path("postulaciones/", transito.postulaciones, name="postulaciones"),
    path("denuncias/", denuncias.denuncias, name="denuncias"),
    path("comederos/", mapa.comederos, name="comederos"),
    path("comederos/nuevo/", mapa.editar_comedero, name="nuevo_comedero"),
    path("comederos/<int:pk>/", mapa.editar_comedero, name="editar_comedero"),
    path("comederos/<int:pk>/eliminar/", mapa.eliminar_comedero, name="eliminar_comedero"),
]
