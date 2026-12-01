from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from .models import Permiso, Rol


@login_required
def dashboard(request):
    if not Permiso.controlarAccesoPorRol(request.user, "dashboard", "ver"):
        raise PermissionDenied
    if request.user.rol.nombre == Rol.CLIENTE:
        pendientes = ["Mis citas", "Mis vehículos"]
    else:
        pendientes = ["Clientes y vehículos", "Órdenes de trabajo", "Inventario", "Caja y facturación"]
    return render(request, "seguridad/dashboard.html", {
        "puede_ver_permisos": Permiso.controlarAccesoPorRol(request.user, "permisos", "consultar"),
        "pendientes": pendientes,
    })


@login_required
def permisos_del_taller(request):
    if not Permiso.controlarAccesoPorRol(request.user, "permisos", "consultar"):
        raise PermissionDenied
    return render(request, "seguridad/permisos.html", {
        "permisos": Permiso.objects.select_related("rol").order_by("rol__nombre", "recurso", "accion"),
    })


@sensitive_post_parameters()
@login_required
@require_http_methods(["GET", "POST"])
def cambiar_contrasena(request):
    datos = request.POST if request.method == "POST" else None
    form = PasswordChangeForm(request.user, datos)
    if form.is_valid():
        request.user.cambiarContrasena(form.cleaned_data["new_password1"], request)
        update_session_auth_hash(request, request.user)
        return redirect("dashboard")
    return render(request, "seguridad/cambiar_contrasena.html", {"form": form})
