from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Permiso, Rol, Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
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

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(Rol)
admin.site.register(Permiso)
