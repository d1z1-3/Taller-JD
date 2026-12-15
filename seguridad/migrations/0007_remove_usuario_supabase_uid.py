from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("seguridad", "0006_usuario_supabase_uid")]

    # Al revertir, los vínculos se recuperan desde el respaldo externo.
    operations = [
        migrations.RemoveField(model_name="usuario", name="supabase_uid"),
    ]
