import re

from django import forms

from .models import PerfilUsuario


def normalizar_dni(valor):
    """Acepta 12.345.678, 12 345 678 o 12345678 y devuelve solo los números."""
    return re.sub(r'[.\s-]', '', valor or '')


class RegistroForm(forms.Form):
    """Campos que django-allauth agrega a su formulario de registro."""

    first_name = forms.CharField(label='Nombre', max_length=150)
    last_name = forms.CharField(label='Apellido', max_length=150)
    dni = forms.CharField(label='DNI', max_length=12, help_text='Solo números, sin puntos.')

    def clean_first_name(self):
        return self.cleaned_data['first_name'].strip()

    def clean_last_name(self):
        return self.cleaned_data['last_name'].strip()

    def clean_dni(self):
        dni = normalizar_dni(self.cleaned_data['dni'])
        if not re.fullmatch(r'[0-9]{7,8}', dni):
            raise forms.ValidationError('Ingresá un DNI válido: 7 u 8 números.')
        return dni

    def signup(self, request, user):
        # Allauth llama a este método después de crear el usuario
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        user.save(update_fields=['first_name', 'last_name'])
        perfil, _ = PerfilUsuario.objects.get_or_create(user=user)
        perfil.dni = self.cleaned_data['dni']
        perfil.save(update_fields=['dni'])
