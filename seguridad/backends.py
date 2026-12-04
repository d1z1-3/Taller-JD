from django.contrib.auth.backends import ModelBackend
from django.db import transaction

from .models import Usuario


class AccesoTaller(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None

        if "@" not in username:
            return Usuario.autenticar(username, password)

        with transaction.atomic():
            # Un nombre de usuario existente conserva prioridad aunque parezca un correo.
            if not Usuario.objects.filter(username=username).exists():
                cuentas = list(
                    Usuario.objects.select_for_update()
                    .filter(email__iexact=username)
                    .order_by("pk")
                    .values_list("username", flat=True)[:2]
                )
                if len(cuentas) == 1:
                    username = cuentas[0]
            return Usuario.autenticar(username, password)
