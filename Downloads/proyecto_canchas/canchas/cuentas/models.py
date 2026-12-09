from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    """Usuario del sistema (RF-01). El inicio de sesión acepta ID, usuario o correo."""

    class Rol(models.TextChoices):
        ADMIN = 'ADMIN', 'Administrador de canchas'
        TIENDA = 'TIENDA', 'Encargado de tienda'
        DELEGADO = 'DELEGADO', 'Encargado de equipo'

    email = models.EmailField('correo', unique=True)
    codigo = models.CharField('ID', max_length=20, unique=True)
    rol = models.CharField(max_length=10, choices=Rol.choices, default=Rol.DELEGADO)
    telefono = models.CharField('teléfono', max_length=20, blank=True)

    REQUIRED_FIELDS = ['codigo', 'email', 'first_name']

    class Meta:
        verbose_name = 'usuario'
        verbose_name_plural = 'usuarios'

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.rol = self.Rol.ADMIN
        super().save(*args, **kwargs)

    @property
    def es_admin(self):
        return self.is_superuser or self.rol == self.Rol.ADMIN

    @property
    def es_tienda(self):
        return self.rol == self.Rol.TIENDA

    @property
    def es_delegado(self):
        return self.rol == self.Rol.DELEGADO

    @property
    def nombre(self):
        return self.first_name or self.username

    def __str__(self):
        return f'{self.nombre} ({self.codigo})'
