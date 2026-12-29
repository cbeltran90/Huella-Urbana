from apps.cuentas import geo
from apps.transito import solicitud


def test_el_centro_de_ushuaia_esta_en_la_zona():
    assert geo.en_zona(-68.3040, -54.8025)


def test_un_punto_lejos_de_ushuaia_no_esta_en_la_zona():
    assert not geo.en_zona(-58.3816, -34.6037)  # Buenos Aires


def test_el_mensaje_de_la_zona_es_uno_solo():
    assert solicitud.MENSAJE_FUERA_DE_ZONA == geo.MENSAJE_FUERA_DE_ZONA
