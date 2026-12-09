from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = ('codigo', 'first_name', 'email', 'rol', 'is_active')
    search_fields = ('codigo', 'first_name', 'email', 'username')
    list_filter = ('rol', 'is_active')
    fieldsets = UserAdmin.fieldsets + (('Datos de la liga', {'fields': ('codigo', 'rol', 'telefono')}),)
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Datos de la liga', {'fields': ('codigo', 'first_name', 'email', 'rol', 'telefono')}),
    )
