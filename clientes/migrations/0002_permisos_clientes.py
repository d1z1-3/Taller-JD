from django.db import migrations


def preparar_permisos(apps, schema_editor):
    Rol = apps.get_model("seguridad", "Rol")
    Permiso = apps.get_model("seguridad", "Permiso")
    db = schema_editor.connection.alias
    roles = Rol.objects.using(db).filter(nombre__in=("Administrador", "Recepcionista"))
    for rol in roles:
        acciones = {
            "registrar": "Registrar cliente",
            "buscar": "Buscar clientes",
            "actualizar": "Actualizar cliente",
        }
        if rol.nombre == "Administrador":
            acciones["eliminar"] = "Eliminar cliente"
        for accion, nombre in acciones.items():
            Permiso.objects.using(db).get_or_create(
                rol=rol, recurso="clientes", accion=accion, defaults={"nombre": nombre},
            )


class Migration(migrations.Migration):
    dependencies = [
        ("clientes", "0001_initial"),
        ("seguridad", "0005_usuario_estado"),
    ]
    # Los permisos pueden haber sido configurados por el administrador.
    operations = [migrations.RunPython(preparar_permisos, migrations.RunPython.noop)]
