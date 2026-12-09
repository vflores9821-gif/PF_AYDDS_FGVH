from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.forms import BaseInlineFormSet, inlineformset_factory

from .models import Cancha, Equipo, Gol, Jugador, Partido, Personal, Tarjeta

Usuario = get_user_model()
HORA = forms.TimeInput(format='%H:%M', attrs={'type': 'time'})
FECHA = forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'})
MAX_IMAGEN = 4 * 1024 * 1024


class CanchaForm(forms.ModelForm):
    class Meta:
        model = Cancha
        fields = ['nombre', 'estado', 'hora_apertura', 'hora_cierre', 'notas']
        widgets = {'hora_apertura': HORA, 'hora_cierre': HORA}


class PersonalForm(forms.ModelForm):
    class Meta:
        model = Personal
        fields = ['nombre', 'tipo', 'telefono', 'activo']


class EquipoForm(forms.ModelForm):
    class Meta:
        model = Equipo
        fields = ['nombre', 'escudo', 'delegado', 'activo']
        labels = {'delegado': 'Delegado del equipo', 'activo': 'Dado de alta en el torneo'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        libres = Q(equipo__isnull=True)
        if self.instance.delegado_id:
            libres |= Q(pk=self.instance.delegado_id)
        campo = self.fields['delegado']
        campo.queryset = Usuario.objects.filter(rol='DELEGADO', is_active=True).filter(libres).order_by('first_name')
        campo.empty_label = '— Elige un delegado —'
        campo.help_text = ('Todo equipo necesita un delegado. Si no aparece en la lista, primero regístralo '
                           'en Usuarios con el rol «Encargado de equipo».')


class JugadorForm(forms.ModelForm):
    class Meta:
        model = Jugador
        fields = ['nombre', 'dorsal', 'identificacion']
        labels = {'nombre': 'Nombre completo', 'identificacion': 'Foto de identificación'}
        widgets = {'dorsal': forms.NumberInput(attrs={'min': 0, 'max': 99})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['identificacion'].help_text = 'Imagen PNG o JPG, máximo 4 MB.'
        self.fields['identificacion'].widget.attrs['accept'] = 'image/png,image/jpeg'
        if not self.instance.pk:
            self.fields['identificacion'].required = True

    def clean_dorsal(self):
        dorsal = self.cleaned_data['dorsal']
        usados = Jugador.objects.filter(equipo=self.instance.equipo, dorsal=dorsal).exclude(pk=self.instance.pk)
        if usados.exists():
            raise forms.ValidationError(f'El dorsal {dorsal} ya lo usa otro jugador del equipo.')
        return dorsal

    def clean_identificacion(self):
        archivo = self.cleaned_data.get('identificacion')
        if archivo and hasattr(archivo, 'size') and archivo.size > MAX_IMAGEN:
            raise forms.ValidationError('La imagen pesa más de 4 MB.')
        return archivo


class PartidoForm(forms.ModelForm):
    class Meta:
        model = Partido
        fields = ['fecha', 'hora', 'cancha', 'arbitro', 'crono']
        widgets = {'fecha': FECHA, 'hora': HORA}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['arbitro'].queryset = Personal.objects.filter(tipo='ARBITRO', activo=True)
        self.fields['crono'].queryset = Personal.objects.filter(tipo='CRONO', activo=True)
        self.fields['cancha'].label_from_instance = (
            lambda c: c.nombre if c.disponible else f'{c.nombre} (mantenimiento)')
        for campo in ('arbitro', 'crono'):
            self.fields[campo].empty_label = 'Sin asignar'


class ResultadoForm(forms.ModelForm):
    class Meta:
        model = Partido
        fields = ['goles_local', 'goles_visitante']
        widgets = {
            'goles_local': forms.NumberInput(attrs={'min': 0, 'class': 'marcador'}),
            'goles_visitante': forms.NumberInput(attrs={'min': 0, 'class': 'marcador'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for c in self.fields.values():
            c.required = True


class GenerarRolForm(forms.Form):
    nombre = forms.CharField(label='Nombre del torneo', max_length=80)
    fecha_inicio = forms.DateField(label='Fecha de la primera jornada', widget=FECHA,
                                   help_text='Las demás jornadas se programan cada 7 días.')
    hora_inicio = forms.TimeField(label='Primer partido del día', widget=HORA, initial='18:00')
    duracion_min = forms.IntegerField(label='Duración de cada partido (min)', min_value=20, max_value=180,
                                      initial=60)


class BaseJugadoresFormSet(BaseInlineFormSet):
    """Limita la lista de jugadores a los dos equipos del partido."""

    def __init__(self, *args, jugadores=None, **kwargs):
        self.jugadores = jugadores
        super().__init__(*args, **kwargs)

    def add_fields(self, form, index):
        super().add_fields(form, index)
        if self.jugadores is not None:
            form.fields['jugador'].queryset = self.jugadores
            form.fields['jugador'].label_from_instance = lambda j: f'{j.equipo.nombre} · #{j.dorsal} {j.nombre}'
            form.fields['jugador'].empty_label = '— Jugador —'


GolFormSet = inlineformset_factory(Partido, Gol, formset=BaseJugadoresFormSet, fields=('jugador', 'cantidad'),
                                   extra=2, can_delete=True)
TarjetaFormSet = inlineformset_factory(Partido, Tarjeta, formset=BaseJugadoresFormSet, fields=('jugador', 'tipo'),
                                       extra=2, can_delete=True)
