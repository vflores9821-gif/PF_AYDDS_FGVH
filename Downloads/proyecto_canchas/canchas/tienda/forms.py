from django import forms

from .models import Producto


class ProductoForm(forms.ModelForm):
    class Meta:
        model = Producto
        fields = ['nombre', 'tipo', 'precio', 'existencias', 'minimo', 'activo']
        labels = {'activo': 'Disponible en caja'}
        widgets = {'precio': forms.NumberInput(attrs={'step': '0.01', 'min': 0})}


class ReporteForm(forms.Form):
    TIPOS = [('ingresos', 'Ingresos: ventas, rentas y cobros'), ('rentas', 'Rentas de equipo'),
             ('inventario', 'Inventario de mercancía y equipo')]
    tipo = forms.ChoiceField(choices=TIPOS, label='Reporte')
    desde = forms.DateField(label='Desde', widget=forms.DateInput(attrs={'type': 'date'}), required=False)
    hasta = forms.DateField(label='Hasta', widget=forms.DateInput(attrs={'type': 'date'}), required=False)
    formato = forms.ChoiceField(choices=[('pdf', 'PDF'), ('xlsx', 'Excel')], label='Formato')

    def clean(self):
        d = super().clean()
        if d.get('tipo') != 'inventario':
            if not d.get('desde') or not d.get('hasta'):
                raise forms.ValidationError('Indica el periodo (desde y hasta) para este reporte.')
            if d['desde'] > d['hasta']:
                raise forms.ValidationError('La fecha inicial no puede ser posterior a la final.')
        return d
