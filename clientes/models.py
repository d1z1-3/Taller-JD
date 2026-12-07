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
    estado = models.BooleanField("ficha activa", default=True)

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
    def buscarCliente(cls, criterio, estado=True):
        clientes = cls.objects.filter(estado=estado).order_by("nombre", "id")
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
    def desactivarCliente(self, request):
        cambio = type(self).objects.filter(pk=self.pk, estado=True).update(estado=False)
        self.estado = False
        if not cambio:
            return False
        Auditoria.registrarEvento(
            request.user, request, "desactivarCliente", f"Cliente {self.pk}",
        )
        return True
