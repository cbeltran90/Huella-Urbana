from django.db import migrations, models

OPCIONES = [('coincidencia_transito', 'Coincidencia de tránsito'), ('coincidencia_busqueda', 'Coincidencia de búsqueda'), ('favorito', 'Favorito'), ('vinculacion', 'Vinculación'), ('novedad', 'Novedad'), ('evento', 'Evento'), ('vencimiento_plazo', 'Vencimiento de plazo'), ('resultado_postulacion', 'Resultado de postulación'), ('postulacion_recibida', 'Postulación recibida'), ('alerta_sanitaria', 'Alerta sanitaria'), ('avistamiento_peligroso', 'Avistamiento peligroso'), ('sistema', 'Aviso del sistema')]


class Migration(migrations.Migration):
    dependencies = [
        ("notificaciones", "0003_preferencias_y_suscripcion_push"),
    ]

    operations = [
        migrations.AlterField(
            model_name="notificacion",
            name="tipo",
            field=models.CharField(choices=OPCIONES, max_length=25),
        ),
        migrations.AlterField(
            model_name="preferencianotificacion",
            name="tipo",
            field=models.CharField(choices=OPCIONES, max_length=25),
        ),
    ]
