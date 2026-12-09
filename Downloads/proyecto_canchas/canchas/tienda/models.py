from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Producto(models.Model):
    class Tipo(models.TextChoices):
        VENTA = 'VENTA', 'Producto de venta'
        RENTA = 'RENTA', 'Equipo de renta'
        SERVICIO = 'SERVICIO', 'Cobro (arbitraje, inscripción...)'

    nombre = models.CharField(max_length=80)
    tipo = models.CharField(max_length=10, choices=Tipo.choices, default=Tipo.VENTA)
    precio = models.DecimalField(max_digits=9, decimal_places=2, validators=[MinValueValidator(Decimal('0'))])
    existencias = models.PositiveIntegerField(default=0, help_text='Piezas disponibles. No aplica a cobros.')
    minimo = models.PositiveIntegerField('mínimo', default=3, help_text='Avisar cuando queden esta cantidad o menos.')
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['tipo', 'nombre']

    @property
    def controla_stock(self):
        return self.tipo != self.Tipo.SERVICIO

    @property
    def bajo(self):
        return self.controla_stock and self.existencias <= self.minimo

    def __str__(self):
        return self.nombre


class Venta(models.Model):
    class Pago(models.TextChoices):
        EFECTIVO = 'EFECTIVO', 'Efectivo'
        TARJETA = 'TARJETA', 'Tarjeta'
        TRANSFERENCIA = 'TRANSFERENCIA', 'Transferencia'

    fecha = models.DateTimeField(auto_now_add=True)
    cajero = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='ventas')
    equipo = models.ForeignKey('liga.Equipo', null=True, blank=True, on_delete=models.SET_NULL)
    cliente = models.CharField(max_length=80, blank=True)
    forma_pago = models.CharField(max_length=15, choices=Pago.choices, default=Pago.EFECTIVO)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ['-fecha']

    @property
    def folio(self):
        return f'T-{self.pk:06d}'

    @property
    def a_nombre_de(self):
        return self.equipo.nombre if self.equipo_id else (self.cliente or 'Público en general')


class LineaVenta(models.Model):
    venta = models.ForeignKey(Venta, on_delete=models.CASCADE, related_name='lineas')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name='lineas')
    descripcion = models.CharField(max_length=80)
    tipo = models.CharField(max_length=10, choices=Producto.Tipo.choices)
    cantidad = models.PositiveIntegerField()
    precio_unitario = models.DecimalField(max_digits=9, decimal_places=2)
    devueltas = models.PositiveIntegerField(default=0)

    @property
    def subtotal(self):
        return self.cantidad * self.precio_unitario

    @property
    def pendientes(self):
        return self.cantidad - self.devueltas if self.tipo == Producto.Tipo.RENTA else 0
