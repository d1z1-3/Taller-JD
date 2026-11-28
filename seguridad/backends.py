from django.contrib.auth.backends import ModelBackend
from .models import Usuario


class AccesoTaller(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is not None and password is not None:
            return Usuario.autenticar(username, password)
        return None
