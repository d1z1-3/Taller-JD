from django.contrib.sessions.models import Session
from django.core.management.base import BaseCommand
from django.utils import timezone
from seguridad.models import Sesion


class Command(BaseCommand):
    help = "Marca las sesiones vencidas del taller y limpia las sesiones Django caducadas."

    def handle(self, *args, **options):
        cantidad = Sesion.objects.filter(activa=True, fechaExpiracion__lte=timezone.now()).update(activa=False)
        Session.objects.filter(expire_date__lte=timezone.now()).delete()
        self.stdout.write(f"Sesiones de dominio vencidas: {cantidad}")
