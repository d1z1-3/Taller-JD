from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.urls import path

from .models import Permiso, Rol, Usuario


class CorreoUnicoMixin:
    def clean_email(self):
        correo = self.cleaned_data["email"]
        if Usuario.objects.exclude(pk=self.instance.pk).filter(email__iexact=correo).exists():
            raise ValidationError("Ese correo ya está registrado.")
        return correo


class UsuarioAltaForm(CorreoUnicoMixin, AdminUserCreationForm):
    class Meta(AdminUserCreationForm.Meta):
        model = Usuario


class UsuarioCambioForm(CorreoUnicoMixin, UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = Usuario

    def clean(self):
        datos = super().clean()
        cambios = {campo: datos[campo] for campo in self.changed_data if campo in datos}
        try:
            self.instance.validarUltimoAdministrador(cambios)
        except ValidationError as error:
            campo = next(c for c in ("rol", "is_staff", "is_superuser", "estado") if c in cambios)
            self.add_error(campo, error)
        return datos


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    add_form = UsuarioAltaForm
    form = UsuarioCambioForm
    change_form_template = "seguridad/admin/editar_usuario.html"
    list_display = ("username", "nombreCompleto", "rol", "estado", "is_staff")
    list_filter = ("is_staff", "is_superuser", "estado", "groups")
    ordering = ("username",)
    search_fields = ("username", "email", "nombreCompleto")
    filter_horizontal = ("groups", "user_permissions")
    readonly_fields = ("last_login", "intentosFallidos", "bloqueadoHasta")
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Cuenta del taller", {"fields": ("nombreCompleto", "email", "rol", "estado")}),
        ("Acceso técnico", {"fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Actividad", {"fields": ("last_login", "intentosFallidos", "bloqueadoHasta")}),
    )
    add_fieldsets = ((None, {"fields": ("username", "email", "nombreCompleto", "rol",
                                        "password1", "password2")}),)

    def get_readonly_fields(self, request, obj=None):
        campos = super().get_readonly_fields(request, obj)
        if obj is None:
            return campos
        if obj.estado:
            return (*campos, "username", "estado")
        return (*campos, "username")

    def has_change_permission(self, request, obj=None):
        usuario = request.user
        return usuario.is_superuser and usuario.rol.nombre == Rol.ADMINISTRADOR

    def has_add_permission(self, request):
        return self.has_change_permission(request)

    def has_view_permission(self, request, obj=None):
        return self.has_change_permission(request, obj)

    def has_module_permission(self, request):
        return self.has_change_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if change:
            obj.actualizarUsuario(request, form.changed_data)
        else:
            obj.registrarUsuario()

    def get_urls(self):
        return [
            path(
                "<uuid:usuario_id>/desactivar/",
                self.admin_site.admin_view(self.confirmar_desactivacion),
                name="seguridad_usuario_desactivar",
            ),
            *super().get_urls(),
        ]

    def confirmar_desactivacion(self, request, usuario_id):
        if request.method not in ("GET", "POST"):
            return HttpResponseNotAllowed(["GET", "POST"])
        if not self.has_change_permission(request):
            raise PermissionDenied
        usuario = self.get_object(request, str(usuario_id))
        if usuario is None:
            raise Http404

        if not usuario.estado:
            self.message_user(request, "La cuenta ya está inactiva.", messages.WARNING)
            return redirect("admin:seguridad_usuario_change", usuario.pk)

        if request.method == "POST":
            try:
                usuario.desactivarUsuario(request)
            except ValidationError as error:
                self.message_user(request, error.messages[0], messages.ERROR)
            else:
                self.log_change(request, usuario, "Cuenta desactivada.")
                self.message_user(request, "Cuenta desactivada.", messages.SUCCESS)
            return redirect("admin:seguridad_usuario_change", usuario.pk)

        return render(request, "seguridad/admin/desactivar_usuario.html", {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": "Desactivar usuario",
            "usuario": usuario,
        })


@admin.register(Rol)
class RolAdmin(admin.ModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        if obj and obj.nombre in {Rol.ADMINISTRADOR, Rol.CLIENTE}:
            return ("nombre",)
        return super().get_readonly_fields(request, obj)


@admin.register(Permiso)
class PermisoAdmin(admin.ModelAdmin):
    def save_model(self, request, obj, form, change):
        obj.rol.asignarPermiso(obj)
