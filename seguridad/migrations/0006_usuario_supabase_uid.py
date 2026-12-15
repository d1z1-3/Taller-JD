from django.db import migrations, models


class Migration(migrations.Migration):
    # Reconstruye el estado histórico que ya figuraba aplicado en bd-taller.
    dependencies = [("seguridad", "0005_usuario_estado")]

    operations = [
        migrations.AddField(
            model_name="usuario",
            name="supabase_uid",
            field=models.UUIDField(null=True, blank=True, unique=True),
        ),
    ]
