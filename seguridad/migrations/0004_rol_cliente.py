from django.db import migrations


def preparar_rol_cliente(apps, schema_editor):
    db = schema_editor.connection.alias
    rol_model = apps.get_model("seguridad", "Rol")
    permiso_model = apps.get_model("seguridad", "Permiso")
    cliente, _ = rol_model.objects.using(db).get_or_create(
        nombre="Cliente",
        defaults={"descripcion": "Panel de citas y vehículos del cliente."},
    )
    permiso_model.objects.using(db).get_or_create(
        rol=cliente, recurso="dashboard", accion="ver", defaults={"nombre": "Ver panel"}
    )


class Migration(migrations.Migration):
    dependencies = [("seguridad", "0003_alter_usuario_managers")]
    operations = [migrations.RunPython(preparar_rol_cliente, migrations.RunPython.noop)]
