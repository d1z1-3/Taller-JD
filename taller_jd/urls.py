from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import RedirectView
from seguridad import views

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="login"), name="inicio"),
    path("login/", LoginView.as_view(template_name="seguridad/login.html"), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("perfil/contrasena/", views.cambiar_contrasena, name="cambiar_contrasena"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/permisos/", views.permisos_del_taller, name="permisos"),
    path("admin/", admin.site.urls),
]
