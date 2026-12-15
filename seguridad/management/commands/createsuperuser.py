import os
from getpass import getpass

from django.contrib.auth.management import get_default_username
from django.contrib.auth.management.commands.createsuperuser import Command as ComandoDjango
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import CommandError
from django.db import IntegrityError

from seguridad.models import Rol


class Command(ComandoDjango):
    help = "Crea un superusuario del taller y valida su rol y su contraseña."

    def handle(self, *args, **opciones):
        interactivo = opciones["interactive"]
        if interactivo and hasattr(self.stdin, "isatty") and not self.stdin.isatty():
            raise CommandError("Ejecuta createsuperuser en una terminal interactiva o usa --noinput.")

        nombres = (self.UserModel.USERNAME_FIELD, *self.UserModel.REQUIRED_FIELDS)
        try:
            datos = {nombre: self.pedir_dato(nombre, opciones) for nombre in nombres}
            clave = self.pedir_contrasena(self.UserModel(**datos), interactivo)
            gestor = self.UserModel._default_manager.db_manager(opciones["database"])
            gestor.create_superuser(password=clave, **datos)
        except ValidationError as error:
            raise CommandError("\n".join(error.messages)) from error
        except IntegrityError as error:
            raise CommandError("No se pudo guardar la cuenta por una restricción de la base de datos.") from error
        except (KeyboardInterrupt, EOFError):
            raise CommandError("Creación del superusuario cancelada.") from None

        if opciones["verbosity"] >= 1:
            self.stdout.write(self.style.SUCCESS("Superusuario creado correctamente."))

    def pedir_dato(self, nombre, opciones):
        campo = self.UserModel._meta.get_field(nombre)
        valor = opciones[nombre]
        interactivo = opciones["interactive"]
        base = opciones["database"]

        if not interactivo and valor is None:
            valor = os.environ.get(f"DJANGO_SUPERUSER_{nombre.upper()}")
            if valor is None:
                raise CommandError(f"Indica --{nombre} al usar --noinput.")

        predeterminado = None
        if interactivo and nombre == self.UserModel.USERNAME_FIELD and valor is None:
            predeterminado = get_default_username(database=base)
        mensaje = self._get_input_message(campo, predeterminado)

        while True:
            if valor is None:
                valor = input(mensaje)
                if valor == "" and predeterminado:
                    valor = predeterminado
            try:
                return self.validar_dato(campo, valor, base)
            except ValidationError as error:
                if not interactivo:
                    raise
                self.stderr.write("\n".join(error.messages))
                valor = None

    def validar_dato(self, campo, valor, base):
        if campo.name == "rol":
            rol_id = Rol._meta.pk.to_python(valor)
            try:
                return Rol.objects.using(base).get(pk=rol_id)
            except Rol.DoesNotExist:
                raise ValidationError("El rol indicado no existe en la base de datos.") from None

        if campo.name == self.UserModel.USERNAME_FIELD:
            error = self._validate_username(valor, campo.verbose_name, base)
            if error:
                raise ValidationError(error)
            return valor

        valor = campo.clean(valor, None)
        if campo.name == "email" and self.UserModel.objects.using(base).filter(email__iexact=valor).exists():
            raise ValidationError("Ese correo ya está registrado.")
        return valor

    def pedir_contrasena(self, usuario, interactivo):
        if not interactivo:
            clave = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
            if clave is not None:
                self.validar_contrasena(clave, usuario)
            return clave

        while True:
            clave = getpass("Contraseña: ")
            if clave != getpass("Contraseña (otra vez): "):
                self.stderr.write("Las contraseñas no coinciden.")
                continue
            try:
                self.validar_contrasena(clave, usuario)
            except ValidationError as error:
                self.stderr.write("\n".join(error.messages))
            else:
                return clave

    def validar_contrasena(self, clave, usuario):
        if not clave.strip():
            raise ValidationError("La contraseña no puede estar vacía.")
        validate_password(clave, usuario)
