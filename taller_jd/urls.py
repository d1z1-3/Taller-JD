from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import RedirectView
from seguridad import views
from seguridad.forms import AccesoTallerForm

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="login"), name="inicio"),
    path(
        "login/",
        LoginView.as_view(template_name="seguridad/login.html", authentication_form=AccesoTallerForm),
        name="login",
    ),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("perfil/seguridad/", views.seguridad_cuenta, name="seguridad_cuenta"),
    path("perfil/correo/", views.cambiar_correo, name="cambiar_correo"),
    path("perfil/contrasena/", views.cambiar_contrasena, name="cambiar_contrasena"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/clientes/", views.clientes_demo, name="clientes_demo"),
    path("dashboard/clientes/nuevo/", views.clientes_demo, {"pantalla": "nuevo"}, name="cliente_nuevo_demo"),
    path("dashboard/clientes/<int:ficha_id>/", views.clientes_demo, {"pantalla": "ficha"}, name="cliente_ficha_demo"),
    path("dashboard/clientes/<int:ficha_id>/editar/", views.clientes_demo, {"pantalla": "editar"}, name="cliente_editar_demo"),
    path("dashboard/clientes/<int:ficha_id>/eliminar/", views.clientes_demo, {"pantalla": "eliminar"}, name="cliente_eliminar_demo"),
    path("dashboard/permisos/", views.permisos_del_taller, name="permisos"),
    path("admin/", admin.site.urls),
]
