from django.contrib import admin

from .models import LineaVenta, Producto, Venta

admin.site.register(Producto)


class LineaInline(admin.TabularInline):
    model = LineaVenta
    extra = 0


@admin.register(Venta)
class VentaAdmin(admin.ModelAdmin):
    inlines = [LineaInline]
    list_display = ('id', 'fecha', 'cajero', 'total', 'forma_pago')
