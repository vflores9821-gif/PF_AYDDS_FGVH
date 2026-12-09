from datetime import time

from django.core.management.base import BaseCommand

from cuentas.models import Usuario
from liga.models import Cancha, Equipo, Jugador, Personal
from tienda.models import Producto

SUPER_USUARIO = 'Hugo'
SUPER_CLAVE = 'Vhfg1998'


class Command(BaseCommand):
    help = 'Crea el superusuario Hugo, las 5 canchas y el catálogo base. Con --demo agrega datos de ejemplo.'

    def add_arguments(self, parser):
        parser.add_argument('--demo', action='store_true', help='Carga equipos, personal y usuarios de ejemplo.')

    def handle(self, *args, **opts):
        hugo, creado = Usuario.objects.get_or_create(username=SUPER_USUARIO, defaults={
            'codigo': 'ADM-001', 'first_name': 'Hugo', 'email': 'hugo@canchas.local',
            'is_staff': True, 'is_superuser': True, 'rol': Usuario.Rol.ADMIN})
        hugo.is_staff = hugo.is_superuser = hugo.is_active = True
        hugo.set_password(SUPER_CLAVE)
        hugo.save()
        self.stdout.write(f'Superusuario {SUPER_USUARIO}: {"creado" if creado else "contraseña restablecida"}.')

        for i in range(1, 6):
            Cancha.objects.get_or_create(nombre=f'Cancha {i}', defaults={
                'hora_apertura': time(16, 0), 'hora_cierre': time(23, 0)})
        for nombre, tipo, precio, stock in [
            ('Arbitraje', 'SERVICIO', 350, 0), ('Inscripción de equipo', 'SERVICIO', 1500, 0),
            ('Registro de jugador', 'SERVICIO', 100, 0),
            ('Balón (renta)', 'RENTA', 40, 6), ('Espinilleras (renta, par)', 'RENTA', 20, 10),
            ('Shorts (renta)', 'RENTA', 25, 8),
            ('Agua 600 ml', 'VENTA', 15, 60), ('Bebida isotónica', 'VENTA', 28, 36),
            ('Calcetas deportivas', 'VENTA', 70, 20)]:
            Producto.objects.get_or_create(nombre=nombre, defaults={'tipo': tipo, 'precio': precio,
                                                                     'existencias': stock})
        self.stdout.write('5 canchas y catálogo base listos.')

        if opts['demo']:
            self._demo()

    def _demo(self):
        def usuario(codigo, nombre, rol):
            u, nuevo = Usuario.objects.get_or_create(username=codigo, defaults={
                'codigo': codigo, 'first_name': nombre, 'email': f'{codigo.lower()}@canchas.local', 'rol': rol})
            if nuevo:
                u.set_password('demo1234')
                u.save()
            return u

        usuario('TIENDA-01', 'Laura Méndez', Usuario.Rol.TIENDA)
        nombres = ['Deportivo Norte', 'Los Halcones', 'Real Barrio', 'Atlético Centro', 'Tigres FC', 'Unión Sur']
        for i, nombre in enumerate(nombres, start=1):
            delegado = usuario(f'DEL-{i:03d}', f'Delegado {nombre}', Usuario.Rol.DELEGADO)
            equipo, _ = Equipo.objects.get_or_create(nombre=nombre, defaults={'delegado': delegado})
            for d in range(1, 9):
                Jugador.objects.get_or_create(equipo=equipo, dorsal=d, defaults={'nombre': f'Jugador {d} de {nombre}'})
        for nombre, tipo in [('Ramón Ortega', 'ARBITRO'), ('Iván Castillo', 'ARBITRO'), ('Sergio Pineda', 'ARBITRO'),
                             ('Marta Solís', 'CRONO'), ('Daniel Rojas', 'CRONO'), ('Elena Vidal', 'CRONO')]:
            Personal.objects.get_or_create(nombre=nombre, defaults={'tipo': tipo})
        self.stdout.write('Datos demo cargados. Usuarios TIENDA-01 y DEL-001..DEL-006, contraseña: demo1234')
