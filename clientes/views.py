from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, RestrictedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from seguridad.views import contexto_panel

from .forms import ClienteForm
from .models import Cliente
from .permisos import puede_gestionar_clientes


def _exigir_permiso(request, accion):
    if not puede_gestionar_clientes(request.user, accion):
        raise PermissionDenied


def _mostrar(request, pantalla, **contexto):
    return render(request, "clientes/clientes.html", {
        **contexto_panel(request), "pantalla": pantalla, **contexto,
    })


@login_required
@require_safe
def listado(request):
    _exigir_permiso(request, "buscar")
    consulta = request.GET.get("q", "").strip()[:150]
    return _mostrar(request, "lista", consulta=consulta, fichas=Cliente.buscarCliente(consulta))


@login_required
@require_safe
def ficha(request, ficha_id):
    _exigir_permiso(request, "buscar")
    cliente = get_object_or_404(Cliente, pk=ficha_id)
    return _mostrar(
        request, "ficha", cliente=cliente,
        puede_editar=puede_gestionar_clientes(request.user, "actualizar"),
        puede_eliminar=puede_gestionar_clientes(request.user, "eliminar"),
    )


def _marcar_identificacion_duplicada(form, error):
    # PostgreSQL informa el nombre de la restricción al perder una carrera de guardado.
    if getattr(getattr(error.__cause__, "diag", None), "constraint_name", None) != "cliente_identificacion_unica":
        raise error
    form.add_error(None, "Ya existe una ficha con ese tipo y número de identificación.")


@login_required
@require_http_methods(["GET", "POST"])
def registrar(request):
    _exigir_permiso(request, "registrar")
    form = ClienteForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            cliente = Cliente.registrarCliente(**form.cleaned_data)
        except IntegrityError as error:
            _marcar_identificacion_duplicada(form, error)
        else:
            messages.success(request, "Cliente registrado.")
            return redirect("clientes:ficha", ficha_id=cliente.pk)
    return _mostrar(request, "nuevo", form=form)


@login_required
@require_http_methods(["GET", "POST"])
def actualizar(request, ficha_id):
    _exigir_permiso(request, "actualizar")
    if request.method == "POST":
        with transaction.atomic():
            cliente = get_object_or_404(Cliente.objects.select_for_update(), pk=ficha_id)
            form = ClienteForm(request.POST, instance=cliente)
            if form.is_valid():
                try:
                    form.instance.actualizarCliente(request, form.fields)
                except IntegrityError as error:
                    _marcar_identificacion_duplicada(form, error)
                else:
                    messages.success(request, "Ficha actualizada.")
                    return redirect("clientes:ficha", ficha_id=cliente.pk)
    else:
        cliente = get_object_or_404(Cliente, pk=ficha_id)
        form = ClienteForm(instance=cliente)
    return _mostrar(request, "editar", cliente=cliente, form=form)


@login_required
@require_http_methods(["GET", "POST"])
def eliminar(request, ficha_id):
    _exigir_permiso(request, "eliminar")
    if request.method == "POST":
        try:
            with transaction.atomic():
                cliente = get_object_or_404(Cliente.objects.select_for_update(), pk=ficha_id)
                cliente.eliminarCliente(request)
        except (ProtectedError, RestrictedError):
            messages.error(request, "La ficha tiene registros asociados y no se puede eliminar.")
            return redirect("clientes:ficha", ficha_id=ficha_id)
        messages.success(request, "Cliente eliminado.")
        return redirect("clientes:listado")
    cliente = get_object_or_404(Cliente, pk=ficha_id)
    return _mostrar(request, "eliminar", cliente=cliente)
