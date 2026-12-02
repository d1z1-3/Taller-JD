from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("seguridad", "0004_rol_cliente")]

    operations = [
        migrations.SeparateDatabaseAndState(
            # El campo cambia de nombre en Django y usa la columna existente.
            state_operations=[
                migrations.RenameField(
                    model_name="usuario",
                    old_name="is_active",
                    new_name="estado",
                ),
                migrations.AlterField(
                    model_name="usuario",
                    name="estado",
                    field=models.BooleanField(
                        "cuenta activa", default=True, db_column="is_active"
                    ),
                ),
            ],
        ),
    ]
