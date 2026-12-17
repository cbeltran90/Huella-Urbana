from datetime import timedelta

import pytest
from django.utils import timezone
from model_bakery import baker

from apps.fichas.fusion import FusionNoPermitida, fusionar_fichas
from apps.fichas.models import FichaAnimal
from apps.imagenes.models import Fotografia
from apps.publicaciones.models import Publicacion
from apps.publicaciones.tests.conftest import hacer_publicacion
from apps.transito.models import Alojamiento, HitoSanitario, PerfilTransito, Postulacion

pytestmark = pytest.mark.django_db

VACUNACION = HitoSanitario.Tipo.VACUNACION
CASTRACION = HitoSanitario.Tipo.CASTRACION


@pytest.fixture
def hogar(carla):
    return PerfilTransito.objects.create(
        usuario=carla,
        especies_aceptadas="perro",
        tamano_maximo="mediano",
        duracion_maxima_dias=30,
        cupo_declarado=3,
    )


def alojar(hogar, ficha, *, abierto):
    hoy = timezone.localdate()
    return Alojamiento.objects.create(
        ficha=ficha,
        hogar=hogar,
        fecha_fin_prevista=hoy + timedelta(days=30),
        fecha_fin_real=None if abierto else hoy,
        motivo_fin="" if abierto else Alojamiento.MotivoFin.RELEVO,
    )


def hito(alojamiento, tipo):
    return HitoSanitario.objects.create(
        ficha=alojamiento.ficha, hogar=alojamiento.hogar, alojamiento=alojamiento, tipo=tipo
    )


@pytest.fixture
def fichas(ana):
    principal = baker.make(FichaAnimal, especie="perro", responsable=ana)
    sobrante = baker.make(FichaAnimal, especie="perro")
    return principal, sobrante


def test_pasan_fotos_publicaciones_y_queda_el_rastro(fichas, beto):
    principal, sobrante = fichas
    foto = baker.make(Fotografia, ficha=sobrante, archivo="x.jpg")
    publicacion = hacer_publicacion(beto, tipo=Publicacion.Tipo.HALLAZGO, ficha=sobrante)

    fusionar_fichas(principal, sobrante)

    foto.refresh_from_db()
    publicacion.refresh_from_db()
    sobrante.refresh_from_db()
    assert foto.ficha == principal
    assert publicacion.ficha == principal
    assert sobrante.fusionada_en == principal


def test_la_principal_hereda_al_cuidador_si_no_tenia(fichas, beto):
    principal, sobrante = fichas
    sobrante.cuidador = beto
    sobrante.save(update_fields=["cuidador"])

    fusionar_fichas(principal, sobrante)

    principal.refresh_from_db()
    sobrante.refresh_from_db()
    assert principal.cuidador == beto
    assert sobrante.cuidador is None


def test_los_hitos_de_la_sobrante_pasan_a_la_principal(fichas, hogar):
    principal, sobrante = fichas
    viejo = alojar(hogar, sobrante, abierto=False)
    hito(viejo, VACUNACION)
    hito(viejo, CASTRACION)

    fusionar_fichas(principal, sobrante)

    tipos = set(principal.hitos_sanitarios.values_list("tipo", flat=True))
    assert tipos == {VACUNACION, CASTRACION}
    assert not sobrante.hitos_sanitarios.exists()


def test_si_el_hito_esta_en_las_dos_se_queda_el_de_la_principal(fichas, hogar):
    principal, sobrante = fichas
    de_la_principal = hito(alojar(hogar, principal, abierto=False), VACUNACION)
    de_la_sobrante = hito(alojar(hogar, sobrante, abierto=False), VACUNACION)
    hito(de_la_sobrante.alojamiento, CASTRACION)

    fusionar_fichas(principal, sobrante)

    assert set(principal.hitos_sanitarios.values_list("tipo", flat=True)) == {
        VACUNACION,
        CASTRACION,
    }
    assert principal.hitos_sanitarios.get(tipo=VACUNACION) == de_la_principal
    de_la_sobrante.refresh_from_db()
    assert de_la_sobrante.ficha == sobrante  # el repetido no se mueve: queda como rastro


def test_no_se_fusiona_si_la_sobrante_esta_alojada(fichas, hogar):
    principal, sobrante = fichas
    alojar(hogar, sobrante, abierto=True)

    with pytest.raises(FusionNoPermitida, match="trámite en curso"):
        fusionar_fichas(principal, sobrante)

    sobrante.refresh_from_db()
    assert sobrante.fusionada_en is None


def test_no_se_fusiona_con_adopcion_vigente(fichas, beto):
    principal, sobrante = fichas
    hacer_publicacion(beto, tipo=Publicacion.Tipo.ADOPCION, ficha=sobrante)

    with pytest.raises(FusionNoPermitida):
        fusionar_fichas(principal, sobrante)


def test_no_se_fusiona_con_postulaciones_activas(fichas, beto):
    principal, sobrante = fichas
    Postulacion.objects.create(
        ficha=sobrante, usuario=beto, tipo=Postulacion.Tipo.ADOPCION, contacto="beto@ejemplo.com"
    )

    with pytest.raises(FusionNoPermitida):
        fusionar_fichas(principal, sobrante)


def test_una_ficha_ya_fusionada_no_se_vuelve_a_fusionar(fichas):
    principal, sobrante = fichas
    fusionar_fichas(principal, sobrante)

    with pytest.raises(FusionNoPermitida):
        fusionar_fichas(principal, sobrante)


def test_las_estadias_cerradas_pasan_con_sus_hitos(fichas, hogar):
    principal, sobrante = fichas
    estadia = alojar(hogar, sobrante, abierto=False)
    hito(estadia, VACUNACION)

    fusionar_fichas(principal, sobrante)

    estadia.refresh_from_db()
    assert estadia.ficha == principal
    assert principal.hitos_sanitarios.get().alojamiento == estadia


def test_la_estadia_con_un_hito_repetido_se_queda_con_la_sobrante(fichas, hogar):
    principal, sobrante = fichas
    hito(alojar(hogar, principal, abierto=False), VACUNACION)
    estadia = alojar(hogar, sobrante, abierto=False)
    hito(estadia, VACUNACION)

    fusionar_fichas(principal, sobrante)

    estadia.refresh_from_db()
    assert estadia.ficha == sobrante
