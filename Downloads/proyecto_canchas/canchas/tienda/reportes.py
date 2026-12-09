"""Construcción y exportación (PDF / Excel) de los reportes de tienda (RF-12)."""
import io
from decimal import Decimal
from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.utils import timezone

from .models import LineaVenta, Producto


def dinero(v):
    return '${:,.2f}'.format(v)


def construir(tipo, desde, hasta):
    """Devuelve (titulo, subtitulo, columnas, filas, resumen[(etiqueta, valor)])."""
    periodo = f'Periodo: {desde:%d/%m/%Y} al {hasta:%d/%m/%Y}' if desde else 'Existencias a la fecha'
    if tipo == 'inventario':
        productos = Producto.objects.all()
        filas = [[p.nombre, p.get_tipo_display(), dinero(p.precio), p.existencias if p.controla_stock else '—',
                  'Activo' if p.activo else 'Baja', 'Reponer' if p.bajo else ''] for p in productos]
        resumen = [('Artículos con existencia baja', sum(1 for p in productos if p.bajo))]
        return ('Reporte de inventario', periodo,
                ['Artículo', 'Tipo', 'Precio', 'Existencias', 'Estado', 'Aviso'], filas, resumen)

    lineas = (LineaVenta.objects.filter(venta__fecha__date__gte=desde, venta__fecha__date__lte=hasta)
              .select_related('venta__cajero', 'venta__equipo').order_by('venta__fecha'))
    if tipo == 'rentas':
        lineas = lineas.filter(tipo=Producto.Tipo.RENTA)
        filas = [[timezone.localtime(l.venta.fecha).strftime('%d/%m/%Y %H:%M'), l.venta.folio, l.venta.a_nombre_de,
                  l.descripcion, l.cantidad, l.devueltas, l.pendientes, dinero(l.subtotal)] for l in lineas]
        total = sum((l.subtotal for l in lineas), Decimal('0'))
        return ('Reporte de rentas', periodo,
                ['Fecha', 'Folio', 'Cliente', 'Equipo', 'Cant.', 'Devueltas', 'Pendientes', 'Importe'], filas,
                [('Rentas registradas', len(filas)), ('Importe de rentas', dinero(total))])

    filas = [[timezone.localtime(l.venta.fecha).strftime('%d/%m/%Y %H:%M'), l.venta.folio,
              l.get_tipo_display(), l.descripcion, l.cantidad, dinero(l.precio_unitario), dinero(l.subtotal),
              l.venta.get_forma_pago_display(), l.venta.cajero.nombre] for l in lineas]
    por_tipo = {}
    for l in lineas:
        por_tipo[l.get_tipo_display()] = por_tipo.get(l.get_tipo_display(), Decimal('0')) + l.subtotal
    resumen = [(k, dinero(v)) for k, v in por_tipo.items()] + [
        ('Total de ingresos', dinero(sum(por_tipo.values(), Decimal('0'))))]
    return ('Reporte de ingresos', periodo,
            ['Fecha', 'Folio', 'Concepto', 'Descripción', 'Cant.', 'P. unit.', 'Subtotal', 'Pago', 'Cajero'],
            filas, resumen)


def a_pdf(titulo, subtitulo, columnas, filas, resumen, liga):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=28, rightMargin=28, topMargin=30,
                            bottomMargin=30, title=titulo)
    est = getSampleStyleSheet()
    el = [Paragraph(escape(liga), est['Heading4']), Paragraph(escape(titulo), est['Title']),
          Paragraph(escape(subtitulo), est['Normal']), Spacer(1, 10)]
    if resumen:
        t = Table([[str(a), str(b)] for a, b in resumen], hAlign='LEFT')
        t.setStyle(TableStyle([('FONTSIZE', (0, 0), (-1, -1), 9), ('LINEBELOW', (0, 0), (-1, -1), 0.25, colors.grey),
                               ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold')]))
        el += [t, Spacer(1, 12)]
    datos = [columnas] + [[str(c) for c in f] for f in filas] if filas else [columnas, ['Sin movimientos'] + [''] * (len(columnas) - 1)]
    t = Table(datos, repeatRows=1)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f3b2c')), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTSIZE', (0, 0), (-1, -1), 8), ('GRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#b9b4a5')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f1e8')])]))
    el.append(t)
    el += [Spacer(1, 10), Paragraph(f'Generado el {timezone.localtime():%d/%m/%Y %H:%M}', est['Normal'])]
    doc.build(el)
    return buf.getvalue()


def a_xlsx(titulo, subtitulo, columnas, filas, resumen, liga):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = 'Reporte'
    ws.append([f'{liga} · {titulo}'])
    ws['A1'].font = Font(bold=True, size=13)
    ws.append([subtitulo])
    ws.append([])
    for a, b in resumen:
        ws.append([a, b])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
    ws.append([])
    ws.append(columnas)
    for c in ws[ws.max_row]:
        c.font = Font(bold=True, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor='1F3B2C')
        c.alignment = Alignment(horizontal='center')
    for f in filas:
        ws.append(list(f))
    for i, col in enumerate(columnas, start=1):
        ancho = max([len(str(col))] + [len(str(f[i - 1])) for f in filas] + [10])
        ws.column_dimensions[chr(64 + i)].width = min(ancho + 3, 45)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def respuesta(formato, tipo, titulo, subtitulo, columnas, filas, resumen, liga):
    nombre = f'{tipo}_{timezone.localdate():%Y%m%d}'
    if formato == 'pdf':
        r = HttpResponse(a_pdf(titulo, subtitulo, columnas, filas, resumen, liga), content_type='application/pdf')
        r['Content-Disposition'] = f'attachment; filename="{nombre}.pdf"'
    else:
        r = HttpResponse(a_xlsx(titulo, subtitulo, columnas, filas, resumen, liga),
                         content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        r['Content-Disposition'] = f'attachment; filename="{nombre}.xlsx"'
    return r
