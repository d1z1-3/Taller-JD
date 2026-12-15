from django import forms
from django.db.models import Q
from django.contrib.auth.forms import AuthenticationForm

from .models import Usuario


class AccesoTallerForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        identificador = self.fields["username"]
        identificador.max_length = Usuario._meta.get_field("email").max_length
        identificador.widget.attrs.update({
            "maxlength": identificador.max_length,
            "placeholder": "Escribe tu usuario o correo",
            "autocapitalize": "none",
            "spellcheck": "false",
        })
        self.fields["password"].widget.attrs["placeholder"] = "Escribe tu contraseña"

class CambioCorreoForm(forms.Form):
    email = forms.EmailField(label="Correo nuevo", max_length=254)
    clave = forms.CharField(label="Contraseña actual", strip=False,
                            widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))

    def __init__(self, usuario, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if self.usuario.email.lower() == email:
            raise forms.ValidationError("Introduce un correo diferente al actual.")
        conflicto = Q(email__iexact=email) | Q(username__iexact=email)
        if Usuario.objects.exclude(pk=self.usuario.pk).filter(conflicto).exists():
            raise forms.ValidationError("Ese correo no está disponible.")
        return email

    def clean_clave(self):
        clave = self.cleaned_data["clave"]
        if not self.usuario.check_password(clave):
            raise forms.ValidationError("La contraseña actual es incorrecta.")
        return clave
