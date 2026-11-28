from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm

from .models import Permiso, Rol, Usuario


class UsuarioCambioForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = Usuario

    def clean(self):
        datos = super().clean()
        rol_nuevo = datos.get("rol")
        if self.instance._state.adding or rol_nuevo is None or "is_active" not in datos:
            return datos

        if datos["is_active"] and rol_nuevo.nombre == "Administrador":
            return datos

        # Django Admin conserva este bloqueo hasta terminar de guardar el cambio.
        rol_admin = Rol.objects.select_for_update().filter(nombre="Administrador").first()
        if rol_admin is None:
            return datos

        administradores_activos = Usuario.objects.filter(rol=rol_admin, is_active=True)
        es_administrador_activo = administradores_activos.filter(pk=self.instance.pk).exists()
        if es_administrador_activo and not administradores_activos.exclude(pk=self.instance.pk).exists():
            campo = "is_active" if not datos["is_active"] else "rol"
            self.add_error(campo, "El taller debe conservar al menos un administrador activo.")

        return datos


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    form = UsuarioCambioForm
    list_display = ("username", "nombreCompleto", "rol", "is_active", "is_staff")
    ordering = ("username",)
    search_fields = ("username", "email", "nombreCompleto")
    filter_horizontal = ("groups", "user_permissions")
    readonly_fields = ("last_login", "intentosFallidos", "bloqueadoHasta")
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Cuenta del taller", {"fields": ("nombreCompleto", "email", "rol", "is_active")}),
        ("Acceso técnico", {"fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Actividad", {"fields": ("last_login", "intentosFallidos", "bloqueadoHasta")}),
    )
    add_fieldsets = ((None, {"fields": ("username", "email", "nombreCompleto", "rol",
                                        "password1", "password2")}),)

    def get_readonly_fields(self, request, obj=None):
        campos = super().get_readonly_fields(request, obj)
        if obj is not None:
            return (*campos, "username")
        return campos

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(Rol)
admin.site.register(Permiso)
