"""Reglas de negocio de la liga: rol de juegos, tabla de posiciones y sanciones."""
import random
from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Count, Sum

from .models import Cancha, Equipo, Gol, Jornada, Jugador, Partido, Tarjeta, Torneo, minutos


def torneo_actual():
    return Torneo.objects.filter(activo=True).first()


def proxima_jornada(torneo):
    """Primera jornada que todavía tiene partidos sin capturar."""
    if not torneo:
        return None
    return (torneo.jornadas.filter(partidos__jugado=False).distinct().order_by('numero').first()
            or torneo.jornadas.order_by('-numero').first())


# ---------------------------------------------------------------- rol de juegos (RF-06)
def round_robin(equipos):
    """Método del círculo: todos contra todos, ningún enfrentamiento se repite."""
    equipos = list(equipos)
    if len(equipos) % 2:
        equipos.append(None)  # descansa
    n = len(equipos)
    rondas = []
    for r in range(n - 1):
        pares = []
        for i in range(n // 2):
            a, b = equipos[i], equipos[n - 1 - i]
            if a is not None and b is not None:
                pares.append((a, b) if (r + i) % 2 == 0 else (b, a))
        rondas.append(pares)
        equipos = [equipos[0], equipos[-1]] + equipos[1:-1]
    return rondas


def horarios_disponibles(canchas, hora_inicio, duracion):
    """Lista ordenada de (hora, cancha) dentro del horario de cada cancha."""
    huecos = []
    for cancha in canchas:
        t = max(minutos(hora_inicio), minutos(cancha.hora_apertura))
        while t + duracion <= minutos(cancha.hora_cierre):
            huecos.append((t, cancha))
            t += duracion
    huecos.sort(key=lambda h: (h[0], h[1].nombre))
    return huecos


@transaction.atomic
def generar_rol(nombre, fecha_inicio, hora_inicio, duracion):
    equipos = list(Equipo.objects.filter(activo=True))
    if len(equipos) < 2:
        raise ValueError('Se necesitan al menos 2 equipos activos para generar el rol.')
    canchas = list(Cancha.objects.filter(estado=Cancha.Estado.DISPONIBLE))
    if not canchas:
        raise ValueError('No hay canchas disponibles: todas están en mantenimiento.')

    random.shuffle(equipos)
    rondas = round_robin(equipos)
    huecos = horarios_disponibles(canchas, hora_inicio, duracion)
    if len(huecos) < len(equipos) // 2:
        raise ValueError('No hay suficientes horarios para programar todos los partidos de una jornada. '
                         'Adelanta la hora de inicio o reduce la duración.')

    # Un rol vigente sin resultados capturados se reemplaza; si ya tiene resultados se conserva en historial.
    for anterior in Torneo.objects.filter(activo=True):
        if Partido.objects.filter(jornada__torneo=anterior, jugado=True).exists():
            anterior.activo = False
            anterior.save(update_fields=['activo'])
        else:
            anterior.delete()

    torneo = Torneo.objects.create(nombre=nombre, duracion_min=duracion)
    por_jornada = len(equipos) // 2
    for numero, pares in enumerate(rondas, start=1):
        fecha = fecha_inicio + timedelta(days=7 * (numero - 1))
        jornada = Jornada.objects.create(torneo=torneo, numero=numero, fecha=fecha)
        pares = list(pares)
        random.shuffle(pares)
        for (local, visita), (t, cancha) in zip(pares, huecos[:por_jornada]):
            Partido.objects.create(jornada=jornada, local=local, visitante=visita, cancha=cancha,
                                   fecha=fecha, hora=datetime(2000, 1, 1, t // 60, t % 60).time())
    return torneo


# ---------------------------------------------------------------- tabla de posiciones (RF-09)
def tabla_posiciones(torneo):
    filas = {}

    def fila(e):
        return filas.setdefault(e.pk, {'equipo': e, 'pj': 0, 'pg': 0, 'pe': 0, 'pp': 0, 'gf': 0, 'gc': 0,
                                       'dif': 0, 'pts': 0})

    partidos = Partido.objects.filter(jornada__torneo=torneo).select_related('local', 'visitante')
    for p in partidos:
        fila(p.local), fila(p.visitante)
    for p in partidos:
        if not p.jugado:
            continue
        a, b = fila(p.local), fila(p.visitante)
        a['pj'] += 1
        b['pj'] += 1
        a['gf'] += p.goles_local
        a['gc'] += p.goles_visitante
        b['gf'] += p.goles_visitante
        b['gc'] += p.goles_local
        if p.goles_local > p.goles_visitante:
            a['pg'] += 1; b['pp'] += 1; a['pts'] += 3
        elif p.goles_local < p.goles_visitante:
            b['pg'] += 1; a['pp'] += 1; b['pts'] += 3
        else:
            a['pe'] += 1; b['pe'] += 1; a['pts'] += 1; b['pts'] += 1
    for f in filas.values():
        f['dif'] = f['gf'] - f['gc']
    orden = sorted(filas.values(), key=lambda f: (-f['pts'], -f['dif'], -f['gf'], f['equipo'].nombre.lower()))
    for i, f in enumerate(orden, start=1):
        f['pos'] = i
    return orden


def goleadores(torneo, limite=10):
    return (Gol.objects.filter(partido__jornada__torneo=torneo)
            .values('jugador__nombre', 'jugador__dorsal', 'jugador__equipo__nombre')
            .annotate(total=Sum('cantidad')).order_by('-total', 'jugador__nombre')[:limite])


# ---------------------------------------------------------------- sanciones (RF-08)
def suspensiones_para(jornada):
    """Jugadores que no pueden jugar en `jornada` por lo ocurrido en las anteriores.

    * Tarjeta roja directa en la jornada inmediata anterior: 1 partido.
    * Dos amarillas en un mismo partido (cuenta como expulsión): 1 partido.
    * Cada 3 amarillas acumuladas en el torneo: 1 partido.
    Devuelve {jugador_id: (Jugador, motivo)}.
    """
    n = jornada.numero
    if n <= 1:
        return {}
    base = Tarjeta.objects.filter(partido__jornada__torneo=jornada.torneo, partido__jugado=True)
    motivos = {}
    for t in base.filter(tipo=Tarjeta.Tipo.ROJA, partido__jornada__numero=n - 1):
        motivos[t.jugador_id] = 'Tarjeta roja'
    dobles = (base.filter(tipo=Tarjeta.Tipo.AMARILLA, partido__jornada__numero=n - 1)
              .values('jugador_id', 'partido_id').annotate(c=Count('id')).filter(c__gte=2))
    for d in dobles:
        motivos.setdefault(d['jugador_id'], 'Doble amarilla')

    def acumuladas(hasta):
        return dict(base.filter(tipo=Tarjeta.Tipo.AMARILLA, partido__jornada__numero__lte=hasta)
                    .values_list('jugador_id').annotate(c=Count('id')))

    hasta_ahora, antes = acumuladas(n - 1), acumuladas(n - 2)
    for jid, c in hasta_ahora.items():
        if c // 3 > antes.get(jid, 0) // 3:
            motivos.setdefault(jid, '3 amarillas acumuladas')
    jugadores = Jugador.objects.select_related('equipo').in_bulk(motivos.keys())
    return {jid: (jugadores[jid], motivo) for jid, motivo in motivos.items() if jid in jugadores}
