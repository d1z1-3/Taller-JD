from django import forms

from .models import Cliente


class ClienteForm(forms.ModelForm):
    tipoIdentificacion = forms.ChoiceField(
        label="Tipo de identificación",
        choices=[("", "Seleccionar"), ("CC", "CC"), ("CE", "CE"), ("Pasaporte", "Pasaporte")],
    )

    class Meta:
        model = Cliente
        fields = (
            "tipoIdentificacion", "numeroIdentificacion", "nombre",
            "telefono", "correo", "direccion",
        )
        widgets = {"telefono": forms.TextInput(attrs={"type": "tel"})}

    def clean_numeroIdentificacion(self):
        return self.cleaned_data["numeroIdentificacion"].upper()
