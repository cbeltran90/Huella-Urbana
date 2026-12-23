from django.db import migrations
from django.db.models import Case, Value, When


def solo_administradores(apps, schema_editor):
    """Deja is_staff solo en las cuentas con rol administrador: los moderadores ya no entran
    al admin de Django, trabajan desde el panel de moderación."""
    Usuario = apps.get_model("cuentas", "Usuario")
    Usuario.objects.update(
        is_staff=Case(When(rol="administrador", then=Value(True)), default=Value(False))
    )


def moderadores_tambien(apps, schema_editor):
    """Vuelve a la regla anterior: moderadores y administradores entran al admin."""
    Usuario = apps.get_model("cuentas", "Usuario")
    Usuario.objects.update(
        is_staff=Case(
            When(rol__in=["moderador", "administrador"], then=Value(True)),
            default=Value(False),
        )
    )


class Migration(migrations.Migration):
    dependencies = [
        ("cuentas", "0007_perfil_adoptante"),
    ]

    operations = [
        migrations.RunPython(solo_administradores, moderadores_tambien),
    ]