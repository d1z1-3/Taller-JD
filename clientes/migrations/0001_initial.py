import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Cliente',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('tipoIdentificacion', models.CharField(max_length=30, verbose_name='Tipo de identificación')),
                ('numeroIdentificacion', models.CharField(max_length=40, verbose_name='Número de identificación')),
                ('nombre', models.CharField(max_length=150, verbose_name='Nombre completo')),
                ('direccion', models.CharField(max_length=200, verbose_name='Dirección')),
                ('telefono', models.CharField(max_length=30, verbose_name='Teléfono')),
                ('correo', models.EmailField(max_length=254, verbose_name='Correo electrónico')),
                ('usuario', models.OneToOneField(blank=True, db_column='usuarioId', null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=('tipoIdentificacion', 'numeroIdentificacion'), name='cliente_identificacion_unica', violation_error_message='Ya existe una ficha con ese tipo y número de identificación.')],
            },
        ),
    ]
