from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path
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
    path("clientes/", RedirectView.as_view(pattern_name="clientes:listado", query_string=True)),
    path("dashboard/clientes/", include("clientes.urls")),
    path("dashboard/permisos/", views.permisos_del_taller, name="permisos"),
    path("admin/", admin.site.urls),
]
