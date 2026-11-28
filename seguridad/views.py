from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from .models import Permiso


@login_required
def dashboard(request):
    if not Permiso.controlarAccesoPorRol(request.user, "dashboard", "ver"):
        raise PermissionDenied
    return render(request, "seguridad/dashboard.html", {
        "puede_ver_permisos": Permiso.controlarAccesoPorRol(request.user, "permisos", "consultar"),
        "pendientes": ["Clientes y vehículos", "Órdenes de trabajo", "Inventario", "Caja y facturación"],
    })


@login_required
def permisos_del_taller(request):
    if not Permiso.controlarAccesoPorRol(request.user, "permisos", "consultar"):
        raise PermissionDenied
    return render(request, "seguridad/permisos.html", {
        "permisos": Permiso.objects.select_related("rol").order_by("rol__nombre", "recurso", "accion"),
    })
