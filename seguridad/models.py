import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models, transaction
from django.utils import timezone


class Rol(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nombre = models.CharField(max_length=60, unique=True)
    descripcion = models.CharField(max_length=200)

    def __str__(self):
        return self.nombre


class Permiso(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    rol = models.ForeignKey(Rol, on_delete=models.CASCADE, related_name="permisos", db_column="rolId")
    nombre = models.CharField(max_length=100)
    recurso = models.CharField(max_length=60)
    accion = models.CharField(max_length=40)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["rol", "recurso", "accion"], name="permiso_por_rol")]

    @classmethod
    def controlarAccesoPorRol(cls, usuario, recurso, accion):
        return cls.objects.filter(rol_id=usuario.rol_id, recurso=recurso, accion=accion).exists()

    def __str__(self):
        return f"{self.rol} · {self.nombre}"


class GestorUsuarios(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        # createsuperuser entrega la clave primaria de la FK, no una instancia.
        rol = extra_fields.get("rol")
        if rol is not None and not isinstance(rol, Rol):
            extra_fields["rol_id"] = extra_fields.pop("rol")
        return super().create_superuser(username, email, password, **extra_fields)


class Usuario(AbstractUser):
    objects = GestorUsuarios()
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField("correo", unique=True)
    nombreCompleto = models.CharField(max_length=150)
    first_name = None
    last_name = None
    rol = models.ForeignKey(Rol, on_delete=models.PROTECT, db_column="rolId")
    intentosFallidos = models.PositiveIntegerField(default=0)
    bloqueadoHasta = models.DateTimeField(null=True, blank=True)
    REQUIRED_FIELDS = ["email", "nombreCompleto", "rol"]

    @classmethod
    @transaction.atomic
    def autenticar(cls, username, password):
        try:
            usuario = cls.objects.select_for_update().get(username=username)
        except cls.DoesNotExist:
            cls().set_password(password)
            return None
        ahora = timezone.now()
        if not usuario.is_active or (usuario.bloqueadoHasta and usuario.bloqueadoHasta > ahora):
            return None
        if usuario.bloqueadoHasta:
            usuario.restablecerIntentos()
        if not usuario.check_password(password):
            usuario.registrarIntentoFallido()
            return None
        usuario.restablecerIntentos()
        return usuario

    def registrarIntentoFallido(self):
        self.intentosFallidos += 1
        if self.intentosFallidos >= 3:
            self.bloquearUsuario()
        self.save(update_fields=["intentosFallidos", "bloqueadoHasta"])

    def bloquearUsuario(self):
        self.bloqueadoHasta = timezone.now() + timedelta(minutes=settings.BLOQUEO_MINUTOS)

    def restablecerIntentos(self):
        if self.intentosFallidos or self.bloqueadoHasta:
            self.intentosFallidos = 0
            self.bloqueadoHasta = None
            self.save(update_fields=["intentosFallidos", "bloqueadoHasta"])


class Sesion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(Usuario, on_delete=models.PROTECT, db_column="usuarioId")
    fechaInicio = models.DateTimeField(auto_now_add=True)
    fechaExpiracion = models.DateTimeField(db_index=True)
    activa = models.BooleanField(default=True)

    @classmethod
    def iniciarSesion(cls, request, user, **kwargs):
        cls.objects.filter(pk=request.session.get("sesion_dominio"), usuario=user).update(activa=False)
        sesion = cls.objects.create(usuario=user, fechaExpiracion=request.session.get_expiry_date())
        request.session["sesion_dominio"] = str(sesion.pk)
        request.session.set_expiry(sesion.fechaExpiracion)

    @classmethod
    def validarSesion(cls, request):
        return cls.objects.filter(pk=request.session.get("sesion_dominio"), usuario=request.user,
                                  activa=True, fechaExpiracion__gt=timezone.now()).exists()

    @classmethod
    @transaction.atomic
    def cerrarSesion(cls, request, user, **kwargs):
        if user and cls.objects.filter(pk=request.session.get("sesion_dominio"), usuario=user,
                                       activa=True).update(activa=False):
            Auditoria.registrarEvento(user, request)


class Auditoria(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(Usuario, on_delete=models.PROTECT, db_column="usuarioId")
    fechaHora = models.DateTimeField(auto_now_add=True)
    accion = models.CharField(max_length=60)
    detalle = models.CharField(max_length=200)
    direccionIP = models.GenericIPAddressField(null=True)

    @classmethod
    def registrarEvento(cls, usuario, request):
        cls.objects.create(usuario=usuario, accion="cerrarSesion", detalle="Fin de sesión",
                           direccionIP=request.META.get("REMOTE_ADDR"))
