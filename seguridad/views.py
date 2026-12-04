from django.contrib import messages
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from .forms import CambioCorreoForm
from .models import Auditoria, Permiso, Sesion, Usuario
from .navegacion import ACCESOS_RAPIDOS, MODULOS


ROLES_CLIENTES = {"Administrador", "Recepcionista"}


def contexto_panel(request):
    return {
        "modulos": MODULOS.get(request.user.rol.nombre, []),
        "puede_previsualizar_clientes": (
            request.user.rol.nombre in ROLES_CLIENTES
            and Permiso.controlarAccesoPorRol(request.user, "dashboard", "ver")
        ),
        "puede_ver_permisos": Permiso.controlarAccesoPorRol(request.user, "permisos", "consultar"),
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


# Datos ficticios para revisar la interfaz de Clientes antes de implementar su persistencia.
CLIENTES_DEMO = {
    1: {"id": 1, "tipo": "CC", "numero": "1000000001", "nombre": "Mariana Torres",
        "telefono": "300 555 0124", "correo": "mariana@example.test", "direccion": "Dirección demo 1"},
    2: {"id": 2, "tipo": "CC", "numero": "1000000002", "nombre": "Andrés Rojas",
        "telefono": "310 555 0182", "correo": "andres@example.test", "direccion": "Dirección demo 2"},
}


@login_required
@require_http_methods(["GET"])
def clientes_demo(request, pantalla="lista", ficha_id=None):
    contexto = contexto_panel(request)
    if not contexto["puede_previsualizar_clientes"]:
        raise PermissionDenied
    puede_eliminar = request.user.rol.nombre == "Administrador"
    if pantalla == "eliminar" and not puede_eliminar:
        raise PermissionDenied
    cliente = None
    if ficha_id is not None:
        cliente = CLIENTES_DEMO.get(ficha_id)
        if cliente is None:
            raise Http404
    consulta = request.GET.get("q", "").strip()[:150]
    fichas = [
        ficha for ficha in CLIENTES_DEMO.values()
        if any(consulta.casefold() in ficha[campo].casefold()
               for campo in ("nombre", "numero", "telefono"))
    ]
    return render(request, "seguridad/clientes_demo.html", {
        **contexto, "pantalla": pantalla, "cliente": cliente, "fichas": fichas,
        "consulta": consulta, "puede_eliminar": puede_eliminar,
    })
