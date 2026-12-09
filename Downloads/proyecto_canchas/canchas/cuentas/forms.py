from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password

from .models import Usuario


class LoginForm(AuthenticationForm):
    username = forms.CharField(label='ID, usuario o correo', widget=forms.TextInput(attrs={'autofocus': True}))
    password = forms.CharField(label='Contraseña', strip=False, widget=forms.PasswordInput)
    error_messages = {
        'invalid_login': 'Los datos de acceso no son correctos. Revisa tu ID o correo y tu contraseña.',
        'inactive': 'Esta cuenta está desactivada.',
    }


class UsuarioForm(forms.ModelForm):
    password1 = forms.CharField(label='Contraseña', required=False, strip=False,
                                widget=forms.PasswordInput(render_value=False, attrs={'autocomplete': 'new-password'}))
    password2 = forms.CharField(label='Repetir contraseña', required=False, strip=False,
                                widget=forms.PasswordInput(render_value=False, attrs={'autocomplete': 'new-password'}))

    class Meta:
        model = Usuario
        fields = ['codigo', 'first_name', 'email', 'telefono', 'rol', 'is_active']
        labels = {'codigo': 'ID', 'first_name': 'Nombre completo', 'email': 'Correo electrónico',
                  'is_active': 'Cuenta activa'}

    def __init__(self, *args, editando_propio=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['first_name'].required = True
        self.fields['codigo'].help_text = 'Clave única del usuario, por ejemplo DEL-012.'
        if not self.instance.pk:
            self.fields['password1'].required = True
            self.fields['password2'].required = True
        else:
            self.fields['password1'].help_text = 'Déjala en blanco para conservar la actual.'
        if editando_propio:  # evita que el administrador se quite el acceso a sí mismo
            del self.fields['rol']
            del self.fields['is_active']

    def clean_codigo(self):
        codigo = self.cleaned_data['codigo'].strip()
        choque = Usuario.objects.filter(username__iexact=codigo).exclude(pk=self.instance.pk)
        if choque.exists():
            raise forms.ValidationError('Ya existe un usuario con ese ID.')
        return codigo

    def clean(self):
        datos = super().clean()
        p1, p2 = datos.get('password1'), datos.get('password2')
        if p1 or p2:
            if p1 != p2:
                self.add_error('password2', 'Las contraseñas no coinciden.')
            else:
                try:
                    validate_password(p1, self.instance)
                except forms.ValidationError as e:
                    self.add_error('password1', e)
        return datos

    def save(self, commit=True):
        usuario = super().save(commit=False)
        if not usuario.pk:
            usuario.username = self.cleaned_data['codigo']
        if self.cleaned_data.get('password1'):
            usuario.set_password(self.cleaned_data['password1'])
        if commit:
            usuario.save()
        return usuario
