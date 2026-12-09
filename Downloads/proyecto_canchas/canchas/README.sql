# Sistema de gestión de 5 canchas de fútbol

Python 3.10+ · Django 5 · MariaDB 10.4+

## 1. Base de datos (MariaDB)

```sql
CREATE DATABASE canchas CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'canchas_user'@'localhost' IDENTIFIED BY 'cambia_esta_clave';
GRANT ALL PRIVILEGES ON canchas.* TO 'canchas_user'@'localhost';
FLUSH PRIVILEGES;
```

## 2. Instalación

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # Windows: copy .env.example .env  (ajusta usuario y clave de MariaDB)
python manage.py migrate
python manage.py setup_inicial    # crea superusuario, 5 canchas y catálogo base
python manage.py runserver
```

Abre http://127.0.0.1:8000

- **Superusuario:** `Hugo` / `Vhfg1998` (también entra con su ID `ADM-001` o su correo).
- Para probar con datos de ejemplo: `python manage.py setup_inicial --demo`
  (crea 6 equipos, 8 jugadores por equipo, árbitros, cronos, `TIENDA-01` y `DEL-001`…`DEL-006`, clave `demo1234`).
- Si `mysqlclient` da problemas en Windows/Linux: Linux `sudo apt install libmariadb-dev pkg-config build-essential`.
- Panel técnico de Django: `/admin/`.
- Pruebas automáticas: `USE_SQLITE=1 python manage.py test`.

## 3. Roles

| Rol | Qué ve |
|---|---|
| Administrador de canchas (y Hugo) | Todo: tablero, equipos, canchas, rol, cédulas, usuarios, tienda |
| Encargado de tienda | Cobrar, caja del día, rentas, inventario, reportes; rol y tabla en consulta |
| Encargado de equipo (delegado) | Su plantilla (máx. 15), próximos partidos, rol, tabla y sanciones |

## 4. Requerimientos → dónde están

| Req. | Implementación |
|---|---|
| RF-01 / RF-02 Usuarios | `Usuarios`: alta, edición, baja, búsqueda por ID o nombre |
| RF-03 Equipos | `Equipos y jugadores`: alta/baja en el torneo, delegado obligatorio |
| RF-04 Jugadores | Máx. 15, dorsal único por equipo, identificación PNG/JPG (4 MB) |
| RF-05 Canchas | Tablero con las 5 canchas, mantenimiento, horarios por día |
| RF-06 Rol aleatorio | `Generar rol semanal`: todos contra todos, sin repetir cruces ni empalmes |
| RF-07 Personal | `Programar` en el rol: árbitro y crono con validación de empalmes |
| RF-08 Cédulas y sanciones | Marcador, goleadores y tarjetas; roja, doble amarilla o 3 amarillas = 1 partido |
| RF-09 Tabla | Automática (3-1-0; desempate por diferencia y goles a favor) + goleo individual |
| RF-10 Inventario | Productos, equipo en renta y cobros; renta descuenta y la devolución repone |
| RF-11 Cobros | Ticket con folio imprimible, caja del día por forma de pago |
| RF-12 Reportes | Ingresos, rentas e inventario en PDF o Excel, por semana, mes o rango |

## 5. Supuestos que conviene confirmar

- El sistema no tiene módulo de **egresos** (el documento los menciona en el reporte financiero, pero no define cómo se capturan); hoy los reportes cubren ingresos.
- El rol es de una vuelta (todos contra todos); cada jornada cae 7 días después de la anterior.
- Los precios base (arbitraje $350, inscripción $1,500, registro de jugador $100) son ejemplos: se editan en `Inventario`.
- Los cobros de arbitraje/inscripción/registro se capturan en caja; no se bloquea al equipo por adeudos.
- La tipografía se carga de Google Fonts; sin internet se usa una fuente del sistema.
- En producción: `DEBUG=0`, una `SECRET_KEY` propia, y cambiar la clave de Hugo.
