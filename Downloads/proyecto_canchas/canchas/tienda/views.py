import json
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from cuentas.decorators import rol_requerido
from liga.models import Equipo

from . import reportes
from .forms import ProductoForm, ReporteForm
from .models import LineaVenta, Producto, Venta

tienda = rol_requerido('TIENDA')


# ---------------------------------------------------------------- punto de venta (RF-10, RF-11)
@tienda
def pos(request):
    if request.method == 'POST':
        return _cobrar(request)
    catalogo = [{'id': p.pk, 'nombre': p.nombre, 'tipo': p.tipo, 'precio': float(p.precio),
                 'existencias': p.existencias if p.controla_stock else None}
                for p in Producto.objects.filter(activo=True)]
    return render(request, 'tienda/pos.html', {
        'catalogo': catalogo, 'equipos': Equipo.objects.filter(activo=True),
        'pagos': Venta.Pago.choices, 'tipos': Producto.Tipo.choices,
    })


def _cobrar(request):
    try:
        carrito = json.loads(request.POST.get('carrito', '[]'))
    except json.JSONDecodeError:
        carrito = []
    if not carrito:
        messages.error(request, 'Agrega al menos un artículo o cobro al ticket.')
        return redirect('tienda:pos')

    equipo = Equipo.objects.filter(pk=request.POST.get('equipo') or None).first()
    cliente = request.POST.get('cliente', '').strip()[:80]
    forma = request.POST.get('forma_pago')
    if forma not in Venta.Pago.values:
        forma = Venta.Pago.EFECTIVO

    try:
        with transaction.atomic():
            ids = [int(x['id']) for x in carrito]
            productos = {p.pk: p for p in Producto.objects.select_for_update().filter(pk__in=ids, activo=True)}
            venta = Venta.objects.create(cajero=request.user, equipo=equipo, cliente=cliente, forma_pago=forma)
            total = Decimal('0')
            for item in carrito:
                p = productos.get(int(item['id']))
                cant = int(item['cantidad'])
                if p is None or cant < 1:
                    raise ValueError('Uno de los artículos ya no está disponible.')
                precio = p.precio
                if p.tipo == Producto.Tipo.SERVICIO:
                    if not equipo:
                        raise ValueError('Selecciona el equipo al que se le hace el cobro.')
                    precio = Decimal(str(item.get('precio', p.precio)))
                    if precio < 0:
                        raise ValueError('El monto no puede ser negativo.')
                else:
                    if p.existencias < cant:
                        raise ValueError(f'No hay suficientes existencias de {p.nombre} (quedan {p.existencias}).')
                    p.existencias -= cant
                    p.save(update_fields=['existencias'])
                    if p.tipo == Producto.Tipo.RENTA and not (equipo or cliente):
                        raise ValueError('Indica a quién se le renta: elige un equipo o escribe el nombre.')
                LineaVenta.objects.create(venta=venta, producto=p, descripcion=p.nombre, tipo=p.tipo,
                                          cantidad=cant, precio_unitario=precio)
                total += precio * cant
            venta.total = total
            venta.save(update_fields=['total'])
    except (ValueError, KeyError, TypeError, InvalidOperation) as e:
        messages.error(request, str(e) if isinstance(e, ValueError) else 'El ticket tiene datos inválidos.')
        return redirect('tienda:pos')
    messages.success(request, f'Cobro registrado. Folio {venta.folio}.')
    return redirect('tienda:ticket', pk=venta.pk)


@tienda
def ticket(request, pk):
    venta = get_object_or_404(Venta.objects.select_related('cajero', 'equipo').prefetch_related('lineas'), pk=pk)
    return render(request, 'tienda/ticket.html', {'venta': venta})


# ---------------------------------------------------------------- caja diaria
@tienda
def caja(request):
    try:
        dia = timezone.datetime.strptime(request.GET.get('fecha', ''), '%Y-%m-%d').date()
    except ValueError:
        dia = timezone.localdate()
    ventas = Venta.objects.filter(fecha__date=dia).select_related('cajero', 'equipo').prefetch_related('lineas')
    por_pago, por_tipo = {}, {}
    total = Decimal('0')
    for v in ventas:
        por_pago[v.get_forma_pago_display()] = por_pago.get(v.get_forma_pago_display(), Decimal('0')) + v.total
        total += v.total
        for l in v.lineas.all():
            k = l.get_tipo_display()
            por_tipo[k] = por_tipo.get(k, Decimal('0')) + l.subtotal
    return render(request, 'tienda/caja.html', {'ventas': ventas, 'dia': dia, 'total': total,
                                                'por_pago': por_pago, 'por_tipo': por_tipo})


# ---------------------------------------------------------------- rentas
@tienda
def rentas(request):
    lineas = (LineaVenta.objects.filter(tipo=Producto.Tipo.RENTA).select_related('venta__equipo')
              .order_by('-venta__fecha'))
    pendientes = [l for l in lineas if l.pendientes > 0]
    return render(request, 'tienda/rentas.html', {'pendientes': pendientes})


@tienda
@require_POST
def devolver(request, pk):
    with transaction.atomic():
        linea = get_object_or_404(LineaVenta.objects.select_for_update(), pk=pk, tipo=Producto.Tipo.RENTA)
        try:
            cant = int(request.POST.get('cantidad') or linea.pendientes)
        except ValueError:
            cant = 0
        if cant < 1 or cant > linea.pendientes:
            messages.error(request, f'La cantidad a devolver debe estar entre 1 y {linea.pendientes}.')
        else:
            linea.devueltas += cant
            linea.save(update_fields=['devueltas'])
            p = Producto.objects.select_for_update().get(pk=linea.producto_id)
            p.existencias += cant
            p.save(update_fields=['existencias'])
            messages.success(request, f'Devolución registrada: {cant} × {linea.descripcion}. Inventario actualizado.')
    return redirect('tienda:rentas')


# ---------------------------------------------------------------- inventario (RF-10)
@tienda
def inventario(request):
    tipo = request.GET.get('tipo', '')
    q = request.GET.get('q', '').strip()
    productos = Producto.objects.all()
    if tipo:
        productos = productos.filter(tipo=tipo)
    if q:
        productos = productos.filter(nombre__icontains=q)
    return render(request, 'tienda/inventario.html', {'productos': productos, 'tipo': tipo, 'q': q,
                                                      'tipos': Producto.Tipo.choices})


@tienda
def producto_form(request, pk=None):
    producto = get_object_or_404(Producto, pk=pk) if pk else None
    form = ProductoForm(request.POST or None, instance=producto)
    if request.method == 'POST' and form.is_valid():
        guardado = form.save(commit=False)
        if guardado.tipo == Producto.Tipo.SERVICIO:
            guardado.existencias = 0
        guardado.save()
        messages.success(request, f'«{guardado.nombre}» guardado en el inventario.')
        return redirect('tienda:inventario')
    return render(request, 'formulario.html', {
        'titulo': 'Editar artículo' if producto else 'Nuevo artículo', 'form': form, 'cancelar': 'tienda:inventario'})


@tienda
@require_POST
def producto_baja(request, pk):
    p = get_object_or_404(Producto, pk=pk)
    p.activo = not p.activo
    p.save(update_fields=['activo'])
    messages.success(request, f'«{p.nombre}» {"vuelve a estar disponible" if p.activo else "dado de baja"}.')
    return redirect('tienda:inventario')


@tienda
def producto_eliminar(request, pk):
    p = get_object_or_404(Producto, pk=pk)
    if request.method == 'POST':
        try:
            p.delete()
            messages.success(request, 'Artículo eliminado.')
        except ProtectedError:
            messages.error(request, 'Ya tiene ventas registradas, así que no se puede borrar. Dalo de baja.')
        return redirect('tienda:inventario')
    return render(request, 'confirmar.html', {'mensaje': f'¿Eliminar «{p.nombre}» del inventario?',
                                              'cancelar': 'tienda:inventario'})


# ---------------------------------------------------------------- reportes (RF-12)
@tienda
def reporte(request):
    form = ReporteForm(request.GET or None)
    if request.GET and form.is_valid():
        d = form.cleaned_data
        titulo, sub, cols, filas, resumen = reportes.construir(d['tipo'], d.get('desde'), d.get('hasta'))
        return reportes.respuesta(d['formato'], d['tipo'], titulo, sub, cols, filas, resumen, settings.NOMBRE_LIGA)
    return render(request, 'tienda/reportes.html', {'form': form})
