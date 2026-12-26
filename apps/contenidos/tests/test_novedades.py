from datetime import UTC, datetime, timedelta

import pytest
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone

from apps.contenidos import calendario, novedades
from apps.contenidos.forms import NovedadForm
from apps.contenidos.models import ContenidoInformativo
from apps.cuentas.eliminacion import eliminar_cuenta
from apps.cuentas.models import EstadoCuenta
from apps.notificaciones.envio import contenido as contenido_push
from apps.notificaciones.models import Notificacion

Tipo = ContenidoInformativo.Tipo
NOVEDAD = {
    "tipo": "novedad",
    "titulo": "Vacunación antirrábica",
    "descripcion": "Gratis en todos los barrios.",
    "categoria": "salud",
    "organismo_emisor": "Zoonosis",
    "url_fuente": "https://ejemplo.com/vacunas",
}

pytestmark = pytest.mark.django_db


def evento(**campos):
    datos = {**NOVEDAD, "tipo": "evento", "lugar_evento": "Plaza Malvinas"}
    datos["fecha_evento"] = datetime(2027, 1, 5, 21, 0, tzinfo=UTC)
    return ContenidoInformativo.objects.create(**{**datos, **campos})


def manana():
    return timezone.localtime(timezone.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")


# Quién publica


@pytest.mark.parametrize("rol", ["refugio", "zoonosis", "moderador", "administrador"])
def test_publican_las_organizaciones_y_quienes_moderan(request, rol):
    assert novedades.puede_publicar(request.getfixturevalue(rol))


def test_los_demas_solo_consultan(ana):
    assert not novedades.puede_publicar(ana)
    assert not novedades.puede_publicar(AnonymousUser())
    with pytest.raises(novedades.PublicacionNoPermitida):
        novedades.publicar(ana, **NOVEDAD)
    assert not ContenidoInformativo.objects.exists()


# Publicar avisa a todos


def test_publicar_avisa_a_todas_las_cuentas_activas(refugio, ana, moderador, django_user_model):
    django_user_model.objects.create_user("nueva@ejemplo.com", "Nueva", "clave-de-prueba-1")
    django_user_model.objects.create_user(
        "vieja@ejemplo.com", "Vieja", "clave-de-prueba-1", estado_cuenta=EstadoCuenta.ELIMINADA
    )

    contenido = novedades.publicar(refugio, **NOVEDAD)

    assert contenido.autor == refugio
    avisos = Notificacion.objects.all()
    assert {aviso.usuario for aviso in avisos} == {refugio, ana, moderador}
    aviso = avisos[0]
    assert aviso.tipo == Notificacion.Tipo.NOVEDAD
    assert (aviso.titulo, aviso.mensaje) == ("Vacunación antirrábica", "Novedad de Zoonosis")
    assert aviso.contenido == contenido
    assert aviso.push_enviado_at is None


def test_el_aviso_de_un_evento_dice_cuando_y_donde(refugio):
    datos = {**NOVEDAD, "tipo": "evento", "lugar_evento": "Plaza Malvinas"}
    novedades.publicar(refugio, **datos, fecha_evento=datetime(2027, 1, 5, 21, 0, tzinfo=UTC))

    aviso = Notificacion.objects.get()
    assert aviso.tipo == Notificacion.Tipo.EVENTO
    assert aviso.mensaje == "05/01/2027 a las 18:00 en Plaza Malvinas"


def test_el_push_abre_el_contenido(refugio):
    contenido = novedades.publicar(refugio, **NOVEDAD)

    datos = contenido_push(Notificacion.objects.get())

    assert datos["url"] == f"/contenidos/novedades/{contenido.pk}/"


def test_si_se_elimina_la_cuenta_el_contenido_queda(refugio):
    contenido = novedades.publicar(refugio, **NOVEDAD)

    eliminar_cuenta(refugio)

    contenido.refresh_from_db()
    assert contenido.titulo == NOVEDAD["titulo"]


# El formulario


def test_una_novedad_completa_es_valida():
    assert NovedadForm(NOVEDAD).is_valid()


@pytest.mark.parametrize(
    ("campo", "mensaje"),
    [
        ("tipo", "Elegí si es una novedad o un evento"),
        ("titulo", "Ingresá el título"),
        ("descripcion", "Ingresá la descripción"),
        ("categoria", "Elegí la categoría"),
        ("organismo_emisor", "Ingresá el organismo emisor"),
        ("url_fuente", "Ingresá el enlace a la fuente"),
    ],
)
def test_pide_los_datos_que_faltan(campo, mensaje):
    form = NovedadForm({**NOVEDAD, campo: ""})

    assert not form.is_valid()
    assert form.errors[campo] == [mensaje]


@pytest.mark.parametrize("campo", ["titulo", "descripcion", "organismo_emisor"])
def test_rechaza_el_texto_ofensivo(campo):
    form = NovedadForm({**NOVEDAD, campo: "Una mierda"})

    assert form.errors[campo] == ["Texto ofensivo"]


def test_un_evento_necesita_fecha_y_lugar():
    form = NovedadForm({**NOVEDAD, "tipo": "evento"})

    assert form.errors["fecha_evento"] == ["Ingresá la fecha y la hora"]
    assert form.errors["lugar_evento"] == ["Ingresá el lugar"]


def test_un_evento_no_puede_ser_en_el_pasado():
    datos = {**NOVEDAD, "tipo": "evento", "lugar_evento": "Plaza"}

    assert NovedadForm({**datos, "fecha_evento": manana()}).is_valid()
    pasado = NovedadForm({**datos, "fecha_evento": "2020-01-01T10:00"})
    assert pasado.errors["fecha_evento"] == ["La fecha del evento ya pasó"]


def test_una_novedad_ignora_la_fecha_y_el_lugar():
    form = NovedadForm({**NOVEDAD, "fecha_evento": "cualquiera", "lugar_evento": "Plaza"})

    assert form.is_valid()
    assert (form.cleaned_data["fecha_evento"], form.cleaned_data["lugar_evento"]) == (None, "")


# El calendario


def test_el_enlace_a_google_calendar():
    enlace = calendario.enlace_google(evento())

    assert enlace.startswith("https://calendar.google.com/calendar/render?action=TEMPLATE&")
    assert "dates=20270105T210000Z%2F20270105T220000Z" in enlace
    assert "location=Plaza+Malvinas" in enlace


def test_el_archivo_icalendar():
    texto = calendario.archivo_ics(evento(titulo="Feria; perros, gatos"))

    lineas = texto.split("\r\n")
    assert (lineas[0], lineas[-2], lineas[-1]) == ("BEGIN:VCALENDAR", "END:VCALENDAR", "")
    assert "DTSTART:20270105T210000Z" in lineas
    assert "DTEND:20270105T220000Z" in lineas
    assert r"SUMMARY:Feria\; perros\, gatos" in lineas
    assert "LOCATION:Plaza Malvinas" in lineas


def test_el_archivo_no_deja_inyectar_lineas_ni_se_pasa_de_largo():
    texto = calendario.archivo_ics(evento(descripcion="ñandú " * 40 + "\r\nEND:VEVENT"))

    lineas = texto.split("\r\n")
    assert lineas.count("END:VEVENT") == 1
    assert all(len(linea.encode()) <= 75 for linea in lineas)
    unido = texto.replace("\r\n ", "")
    assert "ñandú " * 40 + r"\nEND:VEVENT" in unido
