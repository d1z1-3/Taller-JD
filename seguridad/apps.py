from django.apps import AppConfig
from django.contrib.auth.signals import user_logged_in, user_logged_out


class SeguridadConfig(AppConfig):
    name = "seguridad"

    def ready(self):
        from .models import Sesion
        user_logged_in.connect(Sesion.iniciarSesion, dispatch_uid="taller.inicio")
        user_logged_out.connect(Sesion.cerrarSesion, dispatch_uid="taller.cierre")
