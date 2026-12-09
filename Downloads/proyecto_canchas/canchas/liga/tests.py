from datetime import date, time

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario
from .models import Cancha, Equipo, Jornada, Jugador, Partido, Personal, Tarjeta
from .services import generar_rol, suspensiones_para, tabla_posiciones

PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
       b'\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x9a\xa0\xa0\x00\x00\x00\x00IEND\xaeB`\x82')


class BaseLiga(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('setup_inicial', '--demo', verbosity=0)
        cls.admin = Usuario.objects.get(username='Hugo')

    def entrar_admin(self):
        self.client.login(username='Hugo', password='Vhfg1998')


class SuperusuarioYUsuarios(BaseLiga):
    def test_superusuario_hugo(self):
        self.assertTrue(self.admin.is_superuser)
        self.assertTrue(self.client.login(username='Hugo', password='Vhfg1998'))

    def test_login_por_id_y_correo(self):
        self.assertTrue(self.client.login(username='ADM-001', password='Vhfg1998'))
        self.assertTrue(self.client.login(username='hugo@canchas.local', password='Vhfg1998'))

    def test_ct_01_1_campos_obligatorios(self):  # CT-01.1
        self.entrar_admin()
        r = self.client.post(reverse('cuentas:usuario_nuevo'), {'codigo': '', 'first_name': ''}, follow=True)
        self.assertContains(r, 'Todos los campos obligatorios deben ser completados')

    def test_alta_usuario_y_busqueda(self):  # CT-01.2 / CT-02
        self.entrar_admin()
        self.client.post(reverse('cuentas:usuario_nuevo'), {
            'codigo': 'DEL-900', 'first_name': 'Carlos Gómez', 'email': 'c@x.com', 'rol': 'DELEGADO',
            'is_active': 'on', 'password1': 'clave123', 'password2': 'clave123'})
        r = self.client.get(reverse('cuentas:usuarios'), {'q': 'Carlos Gómez'})
        self.assertContains(r, 'DEL-900')

    def test_delegado_no_entra_a_usuarios(self):
        self.client.login(username='DEL-001', password='demo1234')
        self.assertEqual(self.client.get(reverse('cuentas:usuarios')).status_code, 403)


class Jugadores(BaseLiga):
    def test_ct_04_2_limite_15(self):
        equipo = Equipo.objects.first()
        for d in range(20, 20 + 15 - equipo.jugadores.count()):
            Jugador.objects.create(equipo=equipo, nombre=f'J{d}', dorsal=d)
        self.client.login(username=equipo.delegado.username, password='demo1234')
        img = SimpleUploadedFile('id.png', PNG, content_type='image/png')
        r = self.client.post(reverse('liga:jugador_nuevo', args=[equipo.pk]),
                             {'nombre': 'Extra', 'dorsal': 99, 'identificacion': img}, follow=True)
        self.assertContains(r, 'límite máximo de 15 jugadores')

    def test_dorsal_repetido(self):
        equipo = Equipo.objects.first()
        self.client.login(username=equipo.delegado.username, password='demo1234')
        img = SimpleUploadedFile('id.png', PNG, content_type='image/png')
        r = self.client.post(reverse('liga:jugador_nuevo', args=[equipo.pk]),
                             {'nombre': 'Otro', 'dorsal': 1, 'identificacion': img})
        self.assertContains(r, 'ya lo usa otro jugador')

    def test_formato_invalido(self):
        equipo = Equipo.objects.first()
        self.client.login(username=equipo.delegado.username, password='demo1234')
        pdf = SimpleUploadedFile('id.pdf', b'%PDF', content_type='application/pdf')
        r = self.client.post(reverse('liga:jugador_nuevo', args=[equipo.pk]),
                             {'nombre': 'X', 'dorsal': 50, 'identificacion': pdf})
        self.assertContains(r, 'PNG o JPG')


class RolYCedulas(BaseLiga):
    def generar(self):
        return generar_rol('Apertura', date(2026, 12, 14), time(18, 0), 60)

    def test_ct_06_1_rol_sin_repetidos_ni_empalmes(self):
        torneo = self.generar()
        self.assertEqual(torneo.jornadas.count(), 5)  # 6 equipos => 5 jornadas
        pares = set()
        for p in Partido.objects.filter(jornada__torneo=torneo):
            par = frozenset([p.local_id, p.visitante_id])
            self.assertNotIn(par, pares)
            pares.add(par)
        self.assertEqual(len(pares), 15)
        for j in torneo.jornadas.all():
            huecos = [(p.hora, p.cancha_id) for p in j.partidos.all()]
            self.assertEqual(len(huecos), len(set(huecos)))
            equipos = [e for p in j.partidos.all() for e in (p.local_id, p.visitante_id)]
            self.assertEqual(len(equipos), len(set(equipos)))

    def test_ct_07_conflicto_de_personal(self):  # CT-07
        torneo = self.generar()
        p1, p2 = torneo.jornadas.first().partidos.all()[:2]
        arbitro = Personal.objects.filter(tipo='ARBITRO').first()
        p1.arbitro = arbitro
        p1.save()
        self.entrar_admin()
        r = self.client.post(reverse('liga:partido_editar', args=[p2.pk]), {
            'fecha': p2.fecha, 'hora': f'{p2.hora:%H:%M}', 'cancha': p2.cancha_id, 'arbitro': arbitro.pk})
        if p1.hora == p2.hora:
            self.assertContains(r, 'ya cuenta con un servicio asignado')

    def test_cancha_en_mantenimiento_bloquea(self):  # CT-05.2
        torneo = self.generar()
        p = torneo.jornadas.first().partidos.first()
        otra = Cancha.objects.exclude(pk=p.cancha_id).first()
        otra.estado = 'MANTENIMIENTO'
        otra.save()
        self.entrar_admin()
        r = self.client.post(reverse('liga:partido_editar', args=[p.pk]), {
            'fecha': p.fecha, 'hora': f'{p.hora:%H:%M}', 'cancha': otra.pk})
        self.assertContains(r, 'mantenimiento')

    def capturar(self, partido, gl, gv, extra=None):
        data = {'goles_local': gl, 'goles_visitante': gv,
                'goles-TOTAL_FORMS': 0, 'goles-INITIAL_FORMS': 0, 'goles-MIN_NUM_FORMS': 0, 'goles-MAX_NUM_FORMS': 1000,
                'tarjetas-TOTAL_FORMS': 0, 'tarjetas-INITIAL_FORMS': 0, 'tarjetas-MIN_NUM_FORMS': 0,
                'tarjetas-MAX_NUM_FORMS': 1000}
        data.update(extra or {})
        return self.client.post(reverse('liga:cedula', args=[partido.pk]), data, follow=True)

    def test_ct_08_09_cedula_tabla_y_sancion(self):
        torneo = self.generar()
        j1, j2 = list(torneo.jornadas.all()[:2])
        partido = j1.partidos.first()
        jugador = partido.local.jugadores.first()
        self.entrar_admin()
        r = self.capturar(partido, 3, 1, {
            'goles-TOTAL_FORMS': 1, 'goles-0-jugador': jugador.pk, 'goles-0-cantidad': 2,
            'tarjetas-TOTAL_FORMS': 1, 'tarjetas-0-jugador': jugador.pk, 'tarjetas-0-tipo': 'ROJA'})
        self.assertContains(r, 'Cédula guardada')
        fila = next(f for f in tabla_posiciones(torneo) if f['equipo'] == partido.local)
        self.assertEqual((fila['pts'], fila['gf'], fila['gc']), (3, 3, 1))
        self.assertIn(jugador.pk, suspensiones_para(j2))
        self.assertNotIn(jugador.pk, suspensiones_para(j1))

    def test_goleadores_no_superan_marcador(self):
        torneo = self.generar()
        partido = torneo.jornadas.first().partidos.first()
        jugador = partido.local.jugadores.first()
        self.entrar_admin()
        r = self.capturar(partido, 1, 0, {'goles-TOTAL_FORMS': 1, 'goles-0-jugador': jugador.pk,
                                          'goles-0-cantidad': 3})
        self.assertContains(r, 'superan el marcador')

    def test_cerrar_jornada_requiere_cedulas(self):
        torneo = self.generar()
        j = torneo.jornadas.first()
        self.entrar_admin()
        r = self.client.post(reverse('liga:jornada_cerrar', args=[j.pk]), follow=True)
        self.assertContains(r, 'faltan')
