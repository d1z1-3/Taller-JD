from django.contrib.auth import logout
from .models import Sesion


class ValidarSesion:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and not Sesion.validarSesion(request):
            logout(request)
        return self.get_response(request)
