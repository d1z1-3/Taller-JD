import uuid

from django.conf import settings
from django.db import models, transaction
from django.db.models import Q

from seguridad.models import Auditoria


class Cliente(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, db_column="usuarioId",
    )
    tipoIdentificacion = models.CharField("Tipo de identificación", max_length=30)
    numeroIdentificacion = models.CharField("Número de identificación", max_length=40)
    nombre = models.CharField("Nombre completo", max_length=150)
    direccion = models.CharField("Dirección", max_length=200)
    telefono = models.CharField("Teléfono", max_length=30)
    correo = models.EmailField("Correo electrónico")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tipoIdentificacion", "numeroIdentificacion"],
                name="cliente_identificacion_unica",
                violation_error_message="Ya existe una ficha con ese tipo y número de identificación.",
            ),
        ]

    @classmethod
    def registrarCliente(cls, **datos):
        return cls.objects.create(**datos)

    @classmethod
    def buscarCliente(cls, criterio):
        clientes = cls.objects.order_by("nombre", "id")
        if not criterio:
            return clientes
        return clientes.filter(
            Q(numeroIdentificacion__icontains=criterio)
            | Q(nombre__icontains=criterio)
            | Q(telefono__icontains=criterio)
        )

    @transaction.atomic
    def actualizarCliente(self, request, campos):
        self.save(update_fields=campos)
        Auditoria.registrarEvento(
            request.user, request, "actualizarCliente", f"Cliente {self.pk}",
        )

    @transaction.atomic
    def eliminarCliente(self, request):
        cliente_id = self.pk
        self.delete()
        Auditoria.registrarEvento(
            request.user, request, "eliminarCliente", f"Cliente {cliente_id}",
        )
