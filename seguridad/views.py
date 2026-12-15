from django.contrib import messages
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from .forms import CambioCorreoForm
from .models import Auditoria, Permiso, Sesion, Usuario
from .navegacion import ACCESOS_RAPIDOS, MODULOS


def contexto_panel(request):
    permisos_panel = set(
        Permiso.objects.filter(
            rol_id=request.user.rol_id,
            recurso__in=("clientes", "permisos"),
        ).values_list("recurso", "accion")
    )
    return {
        "modulos": MODULOS.get(request.user.rol.nombre, []),
        "puede_buscar_clientes": ("clientes", "buscar") in permisos_panel,
        "puede_registrar_clientes": ("clientes", "registrar") in permisos_panel,
        "puede_ver_permisos": ("permisos", "consultar") in permisos_panel,
    }


@login_required
def dashboard(request):
    if not Permiso.controlarAccesoPorRol(request.user, "dashboard", "ver"):
        raise PermissionDenied
    return render(request, "seguridad/dashboard.html", {
        **contexto_panel(request),
        "accesos": ACCESOS_RAPIDOS.get(request.user.rol.nombre, []),
        "puede_abrir_admin": request.user.is_staff and request.user.estado,
    })


@login_required
def permisos_del_taller(request):
    if not Permiso.controlarAccesoPorRol(request.user, "permisos", "consultar"):
        raise PermissionDenied
    return render(request, "seguridad/permisos.html", {
        **contexto_panel(request),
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
        messages.success(request, "Contraseña actualizada.")
        return redirect("dashboard")
    return mostrar_seguridad(request, form=form)


def mostrar_seguridad(request, form=None, correo_form=None):
    usuario = request.user
    sesiones = Sesion.objects.filter(usuario=usuario)
    cambios = Auditoria.objects.filter(usuario=usuario, accion="cambiarContrasena")
    return render(request, "seguridad/cambiar_contrasena.html", {
        **contexto_panel(request),
        "en_seguridad": True,
        "form": form if form is not None else PasswordChangeForm(usuario),
        "correo_form": correo_form if correo_form is not None else CambioCorreoForm(usuario),
        "activas": sesiones.filter(activa=True, fechaExpiracion__gt=timezone.now()).count(),
        "ultimo_inicio": sesiones.order_by("-fechaInicio").values_list("fechaInicio", flat=True).first(),
        "ultimo_cambio": cambios.order_by("-fechaHora").values_list("fechaHora", flat=True).first(),
    })


@login_required
@require_http_methods(["GET"])
def seguridad_cuenta(request):
    return mostrar_seguridad(request)


@sensitive_post_parameters()
@login_required
@require_http_methods(["POST"])
def cambiar_correo(request):
    with transaction.atomic():
        usuario = Usuario.objects.select_for_update().get(pk=request.user.pk)
        form = CambioCorreoForm(usuario, request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    usuario.email = form.cleaned_data["email"]
                    usuario.actualizarUsuario(request, ["email"])
            except IntegrityError:
                if not Usuario.objects.exclude(pk=usuario.pk).filter(email__iexact=usuario.email).exists():
                    raise
                form.add_error("email", "Ese correo no está disponible.")
            else:
                messages.success(request, "Correo electrónico actualizado.")
                return redirect("seguridad_cuenta")
    return mostrar_seguridad(request, correo_form=form)
