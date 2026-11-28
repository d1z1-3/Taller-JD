from django.db import migrations


def preparar_roles(apps, schema_editor):
    rol_model = apps.get_model("seguridad", "Rol")
    permiso_model = apps.get_model("seguridad", "Permiso")
    db = schema_editor.connection.alias
    for nombre, descripcion in [
        ("Administrador", "Supervisa los permisos y el acceso del taller."),
        ("Recepcionista", "Panel de recepción y atención al cliente."),
        ("Mecánico", "Panel de trabajo del área de mecánica."),
    ]:
        rol = rol_model.objects.using(db).create(nombre=nombre, descripcion=descripcion)
        permiso_model.objects.using(db).create(rol=rol, nombre="Ver panel", recurso="dashboard", accion="ver")
        if nombre == "Administrador":
            permiso_model.objects.using(db).create(rol=rol, nombre="Consultar permisos", recurso="permisos", accion="consultar")


class Migration(migrations.Migration):
    dependencies = [("seguridad", "0001_initial")]
    operations = [migrations.RunPython(preparar_roles)]
