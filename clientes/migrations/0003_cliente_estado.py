from django.db import migrations, models


def _renombrar_permiso(apps, schema_editor, anterior, nueva, nombre):
    Permiso = apps.get_model("seguridad", "Permiso")
    permisos = Permiso.objects.using(schema_editor.connection.alias).filter(
        rol__nombre="Administrador", recurso="clientes",
    )
    if not permisos.filter(accion=nueva).exists():
        permisos.filter(accion=anterior).update(accion=nueva, nombre=nombre)


def cambiar_permiso(apps, schema_editor):
    _renombrar_permiso(apps, schema_editor, "eliminar", "desactivar", "Desactivar cliente")


def restaurar_permiso(apps, schema_editor):
    _renombrar_permiso(apps, schema_editor, "desactivar", "eliminar", "Eliminar cliente")


class Migration(migrations.Migration):
    dependencies = [("clientes", "0002_permisos_clientes")]

    operations = [
        migrations.AddField(
            model_name="cliente",
            name="estado",
            field=models.BooleanField("ficha activa", default=True),
        ),
        migrations.RunPython(cambiar_permiso, restaurar_permiso),
    ]
