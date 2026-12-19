from django.urls import path

from . import (
    views,
    vistas_extension,
    vistas_hitos,
    vistas_hogar,
    vistas_ingreso,
    vistas_relevo,
)

app_name = "transito"

urlpatterns = [
    path("perfil/", views.perfil_transito, name="perfil_transito"),
    path("perfil/desactivar/", views.desactivar_perfil_transito, name="desactivar_perfil"),
    path("postular/<int:ficha_pk>/", views.postular, name="postular"),
    path("solicitar/<int:ficha_pk>/", views.solicitar, name="solicitar"),
    path("elegir/<int:ficha_pk>/", views.elegir, name="elegir_hogar"),
    path("postulaciones/<int:pk>/retirar/", views.retirar, name="retirar_postulacion"),
    path(
        "postulaciones/<int:postulacion_pk>/hogar/",
        vistas_hogar.perfil_hogar,
        name="perfil_hogar",
    ),
    path("ingreso/<int:ficha_pk>/", vistas_ingreso.registrar_ingreso, name="registrar_ingreso"),
    path(
        "cancelar-entrega/<int:ficha_pk>/", vistas_ingreso.cancelar_entrega, name="cancelar_entrega"
    ),
    path("hito/<int:ficha_pk>/", vistas_hitos.registrar_hito, name="registrar_hito"),
    path("relevo/<int:ficha_pk>/", vistas_relevo.buscar_relevo, name="buscar_relevo"),
    path("extender/<int:ficha_pk>/", vistas_extension.extender_plazo, name="extender_plazo"),
]
