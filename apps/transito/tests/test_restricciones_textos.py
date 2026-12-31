from apps.transito.models import Alojamiento, Postulacion


def mensajes(modelo):
    return [restriccion.violation_error_message for restriccion in modelo._meta.constraints]


def test_los_mensajes_de_las_restricciones_hablan_de_la_mascota():
    assert "La mascota ya está alojada en un hogar." in mensajes(Alojamiento)
    assert "Ya tenés una postulación activa para esta mascota." in mensajes(Postulacion)
