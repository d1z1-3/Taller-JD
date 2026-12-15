import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models.functions import Upper
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Rol(models.Model):
    ADMINISTRADOR = "Administrador"
    CLIENTE = "Cliente"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nombre = models.CharField(max_length=60, unique=True)
    descripcion = models.CharField(max_length=200)

    def asignarPermiso(self, permiso):
        permiso.rol = self
        permiso.save()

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


class Usuario(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = models.CharField(
        _("username"),
        max_length=150,
        unique=True,
        help_text=_("Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only."),
        validators=[AbstractUser.username_validator],
        error_messages={"unique": _("A user with that username already exists.")},
    )
    password = models.CharField(_("password"), max_length=128)
    email = models.EmailField("correo", unique=True)
    nombreCompleto = models.CharField(max_length=150)
    estado = models.BooleanField("cuenta activa", default=True, db_column="is_active")
    first_name = None
    last_name = None
    rol = models.ForeignKey(Rol, on_delete=models.PROTECT, db_column="rolId")
    intentosFallidos = models.PositiveIntegerField(default=0)
    bloqueadoHasta = models.DateTimeField(null=True, blank=True)
    REQUIRED_FIELDS = ["email", "nombreCompleto", "rol"]

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(
                Upper("email"), name="usuario_email_unico_ci",
                violation_error_message="Ese correo ya está registrado.",
            ),
        ]

    @property
    def is_active(self) -> bool:
        """Interfaz de Django para el estado de la cuenta."""
        return self.estado

    @is_active.setter
    def is_active(self, activa: bool) -> None:
        self.estado = activa

    def registrarUsuario(self):
        # El formulario de Django valida los datos y aplica el hash antes del alta.
        self.save(force_insert=True)

    def validarUltimoAdministrador(self, cambios):
        # Serializar las bajas y leer los permisos vigentes tras tomar el bloqueo.
        if not {"rol", "estado", "is_staff", "is_superuser"}.intersection(cambios):
            return
        rol_admin = Rol.objects.select_for_update().filter(nombre=Rol.ADMINISTRADOR).first()
        if rol_admin is None:
            return
        administradores = Usuario.objects.filter(rol=rol_admin, estado=True)
        actual = administradores.filter(pk=self.pk).first()
        if actual is None:
            return

        otros = administradores.exclude(pk=self.pk)
        conserva_rol = cambios.get("rol", rol_admin) == rol_admin and cambios.get("estado", True)
        if not conserva_rol and not otros.exists():
            raise ValidationError("El taller debe conservar al menos un administrador activo.")

        if actual.is_staff and actual.is_superuser:
            conserva_acceso = conserva_rol and cambios.get("is_staff", True) and cambios.get("is_superuser", True)
            if not conserva_acceso and not otros.filter(is_staff=True, is_superuser=True).exists():
                raise ValidationError("Debe quedar un administrador activo con acceso a la gestión de usuarios.")

    @transaction.atomic
    def actualizarUsuario(self, request, campos):
        campos_editables = {"nombreCompleto", "email", "rol", "estado", "is_staff", "is_superuser"}
        campos_modelo = campos_editables.intersection(campos)
        if campos_modelo:
            self.validarUltimoAdministrador({campo: getattr(self, campo) for campo in campos_modelo})
            self.save(update_fields=campos_modelo)
        if campos:
            Auditoria.registrarEvento(
                request.user, request, "actualizarUsuario", f"Actualización de la cuenta {self.pk}"
            )

    @transaction.atomic
    def desactivarUsuario(self, request):
        self.validarUltimoAdministrador({"estado": False})
        if not Usuario.objects.filter(pk=self.pk, estado=True).update(estado=False):
            raise ValidationError("La cuenta ya está inactiva.")

        self.estado = False
        Sesion.objects.filter(usuario=self, activa=True).update(activa=False)
        Auditoria.registrarEvento(
            request.user, request, "desactivarUsuario", f"Desactivación de la cuenta {self.pk}"
        )

    @transaction.atomic
    def cambiarContrasena(self, nueva_contrasena, request):
        self.set_password(nueva_contrasena)
        self.save(update_fields=["password"])
        Sesion.objects.filter(usuario=self, activa=True).exclude(
            pk=request.session.get("sesion_dominio")
        ).update(activa=False)
        Auditoria.registrarEvento(self, request, "cambiarContrasena", "Cambio de contraseña")

    @classmethod
    @transaction.atomic
    def autenticar(cls, username, password):
        try:
            usuario = cls.objects.select_for_update().get(username=username)
        except cls.DoesNotExist:
            cls().set_password(password)
            return None
        ahora = timezone.now()
        if not usuario.estado or (usuario.bloqueadoHasta and usuario.bloqueadoHasta > ahora):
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
            Auditoria.registrarEvento(user, request, "cerrarSesion", "Fin de sesión")


class Auditoria(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(Usuario, on_delete=models.PROTECT, db_column="usuarioId")
    fechaHora = models.DateTimeField(auto_now_add=True)
    accion = models.CharField(max_length=60)
    detalle = models.CharField(max_length=200)
    direccionIP = models.GenericIPAddressField(null=True)

    @classmethod
    def registrarEvento(cls, usuario, request, accion, detalle):
        cls.objects.create(
            usuario=usuario,
            accion=accion,
            detalle=detalle,
            direccionIP=request.META.get("REMOTE_ADDR"),
        )
