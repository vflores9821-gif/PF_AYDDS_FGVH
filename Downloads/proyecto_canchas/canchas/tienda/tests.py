import json

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from liga.models import Equipo
from .models import Producto, Venta


class Tienda(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('setup_inicial', '--demo', verbosity=0)

    def setUp(self):
        self.client.login(username='TIENDA-01', password='demo1234')

    def cobrar(self, items, **extra):
        data = {'carrito': json.dumps(items), 'forma_pago': 'EFECTIVO'}
        data.update(extra)
        return self.client.post(reverse('tienda:pos'), data, follow=True)

    def test_ct_10_1_renta_descuenta_y_devolucion_repone(self):
        balon = Producto.objects.get(nombre='Balón (renta)')
        antes = balon.existencias
        r = self.cobrar([{'id': balon.pk, 'cantidad': 2}], cliente='Pedro')
        self.assertContains(r, 'Cobro registrado')
        balon.refresh_from_db()
        self.assertEqual(balon.existencias, antes - 2)
        linea = Venta.objects.get().lineas.get()
        self.client.post(reverse('tienda:devolver', args=[linea.pk]), {'cantidad': 2})
        balon.refresh_from_db()
        self.assertEqual(balon.existencias, antes)

    def test_no_vende_mas_de_lo_que_hay(self):
        agua = Producto.objects.get(nombre='Agua 600 ml')
        r = self.cobrar([{'id': agua.pk, 'cantidad': 999}])
        self.assertContains(r, 'No hay suficientes existencias')
        self.assertEqual(Venta.objects.count(), 0)

    def test_ct_11_1_cobro_de_arbitraje_a_equipo(self):
        arb = Producto.objects.get(nombre='Arbitraje')
        equipo = Equipo.objects.first()
        r = self.cobrar([{'id': arb.pk, 'cantidad': 1, 'precio': 350}], equipo=equipo.pk)
        self.assertContains(r, 'Folio')
        self.assertEqual(Venta.objects.get().total, 350)
        r = self.client.get(reverse('tienda:caja'))
        self.assertContains(r, '350.00')

    def test_servicio_exige_equipo(self):
        arb = Producto.objects.get(nombre='Arbitraje')
        r = self.cobrar([{'id': arb.pk, 'cantidad': 1}])
        self.assertContains(r, 'Selecciona el equipo')

    def test_ct_12_reportes(self):
        agua = Producto.objects.get(nombre='Agua 600 ml')
        self.cobrar([{'id': agua.pk, 'cantidad': 2}])
        for formato, tipo_mime in (('pdf', 'application/pdf'), ('xlsx', 'spreadsheetml')):
            r = self.client.get(reverse('tienda:reportes'), {
                'tipo': 'ingresos', 'desde': '2020-01-01', 'hasta': '2099-01-01', 'formato': formato})
            self.assertEqual(r.status_code, 200)
            self.assertIn(tipo_mime, r['Content-Type'])
        r = self.client.get(reverse('tienda:reportes'), {'tipo': 'inventario', 'formato': 'pdf'})
        self.assertEqual(r['Content-Type'], 'application/pdf')

    def test_delegado_sin_acceso_a_tienda(self):
        self.client.logout()
        self.client.login(username='DEL-001', password='demo1234')
        self.assertEqual(self.client.get(reverse('tienda:pos')).status_code, 403)
