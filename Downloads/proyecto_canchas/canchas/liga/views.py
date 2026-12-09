from collections import defaultdict

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from cuentas.decorators import rol_requerido

from .forms import (CanchaForm, EquipoForm, GenerarRolForm, GolFormSet, JugadorForm, PartidoForm, PersonalForm,
                    ResultadoForm, TarjetaFormSet)
from .models import Cancha, Equipo, Jornada, Jugador, MAX_JUGADORES, Partido, Personal, minutos
from .services import (generar_rol, goleadores, horarios_disponibles, proxima_jornada, suspensiones_para,
                       tabla_posiciones, torneo_actual)


# ------------------------------------------------------------------ tablero del administrador
@rol_requerido()
def tablero(request):
    hoy = timezone.localdate()
    torneo = torneo_actual()
    canchas = list(Cancha.objects.all())
    hoy_por_cancha = defaultdict(list)
    for p in Partido.objects.filter(fecha=hoy).select_related('local', 'visitante'):
        hoy_por_cancha[p.cancha_id].append(p)
    for c in canchas:
        c.partidos_hoy = hoy_por_cancha.get(c.pk, [])

    jornada = proxima_jornada(torneo)
    partidos = jornada.partidos.select_related('local', 'visitante', 'cancha', 'arbitro', 'crono') if jornada else []
    return render(request, 'liga/tablero.html', {
        'canchas': canchas, 'torneo': torneo, 'jornada': jornada, 'partidos': partidos, 'hoy': hoy,
        'n_equipos': Equipo.objects.filter(activo=True).count(),
        'n_jugadores': Jugador.objects.filter(equipo__activo=True).count(),
        'sin_personal': Partido.objects.filter(jugado=False, fecha__gte=hoy).filter(
            Q(arbitro__isnull=True) | Q(crono__isnull=True)).count(),
        'cedulas_pendientes': Partido.objects.filter(jugado=False, fecha__lt=hoy).count(),
    })


# ------------------------------------------------------------------ canchas (RF-05)
@rol_requerido()
def canchas_lista(request):
    return render(request, 'liga/canchas.html', {'canchas': Cancha.objects.all()})


@rol_requerido()
def cancha_form(request, pk=None):
    cancha = get_object_or_404(Cancha, pk=pk) if pk else None
    form = CanchaForm(request.POST or None, instance=cancha)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Cancha guardada.')
        return redirect('liga:canchas')
    return render(request, 'formulario.html', {
        'titulo': 'Editar cancha' if cancha else 'Nueva cancha', 'form': form, 'cancelar': 'liga:canchas'})


@rol_requerido()
@require_POST
def cancha_estado(request, pk):
    cancha = get_object_or_404(Cancha, pk=pk)
    if cancha.disponible:
        cancha.estado = Cancha.Estado.MANTENIMIENTO
        pendientes = cancha.partidos.filter(jugado=False, fecha__gte=timezone.localdate()).count()
        aviso = f'{cancha.nombre} pasó a mantenimiento y ya no admite partidos nuevos.'
        if pendientes:
            aviso += f' Ojo: tiene {pendientes} partido(s) programados que conviene mover.'
        messages.warning(request, aviso)
    else:
        cancha.estado = Cancha.Estado.DISPONIBLE
        messages.success(request, f'{cancha.nombre} quedó disponible.')
    cancha.save(update_fields=['estado'])
    return redirect(request.POST.get('volver') or 'liga:tablero')


@rol_requerido()
def cancha_eliminar(request, pk):
    cancha = get_object_or_404(Cancha, pk=pk)
    if request.method == 'POST':
        try:
            cancha.delete()
            messages.success(request, 'Cancha eliminada.')
        except ProtectedError:
            messages.error(request, 'La cancha tiene partidos programados; ponla en mantenimiento en lugar de eliminarla.')
        return redirect('liga:canchas')
    return render(request, 'confirmar.html', {'mensaje': f'¿Eliminar {cancha.nombre}?', 'cancelar': 'liga:canchas'})


@rol_requerido()
def cancha_disponibilidad(request, pk):
    cancha = get_object_or_404(Cancha, pk=pk)
    try:
        fecha = timezone.datetime.strptime(request.GET.get('fecha', ''), '%Y-%m-%d').date()
    except ValueError:
        fecha = timezone.localdate()
    torneo = torneo_actual()
    duracion = torneo.duracion_min if torneo else 60
    ocupados = {p.hora.strftime('%H:%M'): p for p in
                cancha.partidos.filter(fecha=fecha).select_related('local', 'visitante')}
    horas = []
    for t, _ in horarios_disponibles([cancha], cancha.hora_apertura, duracion):
        clave = f'{t // 60:02d}:{t % 60:02d}'
        horas.append({'hora': clave, 'partido': ocupados.get(clave)})
    return render(request, 'liga/cancha_disponibilidad.html', {'cancha': cancha, 'fecha': fecha, 'horas': horas,
                                                               'duracion': duracion})


# ------------------------------------------------------------------ personal (árbitros y cronos)
@rol_requerido()
def personal_lista(request):
    return render(request, 'liga/personal.html', {'personal': Personal.objects.all()})


@rol_requerido()
def personal_form(request, pk=None):
    persona = get_object_or_404(Personal, pk=pk) if pk else None
    form = PersonalForm(request.POST or None, instance=persona)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Personal guardado.')
        return redirect('liga:personal')
    return render(request, 'formulario.html', {
        'titulo': 'Editar personal' if persona else 'Nuevo árbitro o cronometrista', 'form': form,
        'cancelar': 'liga:personal'})


@rol_requerido()
def personal_eliminar(request, pk):
    persona = get_object_or_404(Personal, pk=pk)
    if request.method == 'POST':
        persona.delete()
        messages.success(request, 'Registro eliminado.')
        return redirect('liga:personal')
    return render(request, 'confirmar.html', {'mensaje': f'¿Eliminar a {persona.nombre}?', 'cancelar': 'liga:personal'})


# ------------------------------------------------------------------ equipos (RF-03)
@rol_requerido()
def equipos_lista(request):
    equipos = Equipo.objects.select_related('delegado').annotate(n=Count('jugadores'))
    return render(request, 'liga/equipos.html', {'equipos': equipos, 'maximo': MAX_JUGADORES})


@rol_requerido()
def equipo_form(request, pk=None):
    equipo = get_object_or_404(Equipo, pk=pk) if pk else None
    form = EquipoForm(request.POST or None, request.FILES or None, instance=equipo)
    if request.method == 'POST' and form.is_valid():
        guardado = form.save()
        messages.success(request, f'Equipo «{guardado.nombre}» guardado.')
        return redirect('liga:equipo_detalle', pk=guardado.pk)
    return render(request, 'formulario.html', {
        'titulo': 'Editar equipo' if equipo else 'Registrar equipo', 'form': form, 'multipart': True,
        'cancelar': 'liga:equipos'})


@rol_requerido()
def equipo_detalle(request, pk):
    equipo = get_object_or_404(Equipo.objects.select_related('delegado'), pk=pk)
    return render(request, 'liga/equipo_detalle.html', _contexto_equipo(equipo) | {'admin_vista': True})


@rol_requerido()
@require_POST
def equipo_alta_baja(request, pk):
    equipo = get_object_or_404(Equipo, pk=pk)
    equipo.activo = not equipo.activo
    equipo.save(update_fields=['activo'])
    messages.success(request, f'{equipo.nombre} {"dado de alta" if equipo.activo else "dado de baja"}. '
                              'El cambio aplica al siguiente rol que se genere.')
    return redirect('liga:equipos')


@rol_requerido()
def equipo_eliminar(request, pk):
    equipo = get_object_or_404(Equipo, pk=pk)
    if request.method == 'POST':
        try:
            equipo.delete()
            messages.success(request, 'Equipo eliminado.')
        except ProtectedError:
            messages.error(request, 'El equipo ya tiene partidos en el rol. Dalo de baja en lugar de eliminarlo.')
        return redirect('liga:equipos')
    return render(request, 'confirmar.html', {
        'mensaje': f'¿Eliminar al equipo {equipo.nombre} y a sus {equipo.jugadores.count()} jugadores?',
        'cancelar': 'liga:equipos'})


def _contexto_equipo(equipo):
    torneo = torneo_actual()
    jornada = proxima_jornada(torneo)
    sancionados = {}
    if jornada:
        sancionados = {jid: m for jid, (j, m) in suspensiones_para(jornada).items() if j.equipo_id == equipo.pk}
    jugadores = list(equipo.jugadores.all())
    for j in jugadores:
        j.sancion = sancionados.get(j.pk)
    proximos = (Partido.objects.filter(Q(local=equipo) | Q(visitante=equipo), jugado=False)
                .select_related('local', 'visitante', 'cancha', 'jornada').order_by('fecha', 'hora')[:4])
    return {'equipo': equipo, 'jugadores': jugadores, 'proximos': proximos, 'maximo': MAX_JUGADORES,
            'jornada_sanciones': jornada if sancionados else None}


# ------------------------------------------------------------------ jugadores (RF-04)
def _puede_gestionar(user, equipo):
    return user.es_admin or (user.es_delegado and equipo.delegado_id == user.pk)


def _volver_a(user, equipo):
    return redirect('liga:equipo_detalle', pk=equipo.pk) if user.es_admin else redirect('liga:portal')


@login_required
def jugador_form(request, equipo_id=None, pk=None):
    jugador = get_object_or_404(Jugador.objects.select_related('equipo'), pk=pk) if pk else None
    equipo = jugador.equipo if jugador else get_object_or_404(Equipo, pk=equipo_id)
    if not _puede_gestionar(request.user, equipo):
        raise PermissionDenied
    if not equipo.activo and not request.user.es_admin:
        messages.error(request, 'Tu equipo está dado de baja; contacta al administrador.')
        return redirect('liga:portal')

    instancia = jugador or Jugador(equipo=equipo)
    form = JugadorForm(request.POST or None, request.FILES or None, instance=instancia)
    if request.method == 'POST' and form.is_valid():
        guardado = form.save()
        messages.success(request, f'Jugador #{guardado.dorsal} {guardado.nombre} guardado en {equipo.nombre}.')
        return _volver_a(request.user, equipo)
    elif request.method == 'POST' and form.non_field_errors():
        messages.error(request, form.non_field_errors()[0])
    return render(request, 'formulario.html', {
        'titulo': ('Editar jugador' if jugador else 'Agregar jugador') + f' · {equipo.nombre}',
        'form': form, 'multipart': True,
        'ayuda': f'Plazas usadas: {equipo.jugadores.count()} de {MAX_JUGADORES}.',
        'cancelar_url': reverse('liga:equipo_detalle' if request.user.es_admin else 'liga:portal',
                                args=[equipo.pk] if request.user.es_admin else []),
    })


@login_required
def jugador_eliminar(request, pk):
    jugador = get_object_or_404(Jugador.objects.select_related('equipo'), pk=pk)
    if not _puede_gestionar(request.user, jugador.equipo):
        raise PermissionDenied
    if request.method == 'POST':
        jugador.delete()
        messages.success(request, 'Jugador dado de baja del equipo.')
        return _volver_a(request.user, jugador.equipo)
    return render(request, 'confirmar.html', {
        'mensaje': f'¿Dar de baja a #{jugador.dorsal} {jugador.nombre}?',
        'cancelar_url': reverse('liga:equipo_detalle' if request.user.es_admin else 'liga:portal',
                                args=[jugador.equipo_id] if request.user.es_admin else [])})


# ------------------------------------------------------------------ portal del delegado
@rol_requerido('DELEGADO', admin=False)
def portal(request):
    try:
        equipo = request.user.equipo
    except ObjectDoesNotExist:
        return render(request, 'liga/portal.html', {'equipo': None})
    return render(request, 'liga/portal.html', _contexto_equipo(equipo))


# ------------------------------------------------------------------ rol de juegos (RF-06, RF-07)
@login_required
def rol(request):
    torneo = torneo_actual()
    jornadas = list(torneo.jornadas.all()) if torneo else []
    elegida = None
    if request.GET.get('j', '').isdigit():
        elegida = next((j for j in jornadas if j.numero == int(request.GET['j'])), None)
    elegida = elegida or proxima_jornada(torneo)
    partidos = []
    if elegida:
        partidos = elegida.partidos.select_related('local', 'visitante', 'cancha', 'arbitro', 'crono')
    mi_equipo = getattr(request.user, 'equipo', None) if request.user.es_delegado else None
    return render(request, 'liga/rol.html', {
        'torneo': torneo, 'jornadas': jornadas, 'jornada': elegida, 'partidos': partidos,
        'mi_equipo_id': mi_equipo.pk if mi_equipo else None,
    })


@rol_requerido()
def generar_rol_vista(request):
    actual = torneo_actual()
    form = GenerarRolForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        try:
            torneo = generar_rol(d['nombre'], d['fecha_inicio'], d['hora_inicio'], d['duracion_min'])
        except ValueError as e:
            messages.error(request, str(e))
        else:
            messages.success(request, f'Rol generado: {torneo.jornadas.count()} jornadas, '
                                      f'sin enfrentamientos repetidos ni empalmes de horario.')
            return redirect('liga:rol')
    return render(request, 'liga/generar_rol.html', {
        'form': form, 'actual': actual,
        'actual_con_resultados': bool(actual and Partido.objects.filter(jornada__torneo=actual, jugado=True).exists()),
        'n_equipos': Equipo.objects.filter(activo=True).count(),
        'n_canchas': Cancha.objects.filter(estado=Cancha.Estado.DISPONIBLE).count(),
    })


@rol_requerido()
def partido_editar(request, pk):
    partido = get_object_or_404(Partido.objects.select_related('local', 'visitante', 'jornada__torneo'), pk=pk)
    if partido.jugado:
        messages.error(request, 'El partido ya tiene cédula capturada; no se puede reprogramar.')
        return redirect(f'/liga/rol/?j={partido.jornada.numero}')
    form = PartidoForm(request.POST or None, instance=partido)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Programación y personal guardados.')
            return redirect(f'/liga/rol/?j={partido.jornada.numero}')
        if form.non_field_errors():
            messages.error(request, form.non_field_errors()[0])
    return render(request, 'formulario.html', {
        'titulo': f'{partido.local} vs {partido.visitante}',
        'ayuda': f'Jornada {partido.jornada.numero}. Se valida que la cancha esté disponible, que no haya empalmes '
                 f'y que el personal no tenga otro servicio al mismo tiempo.',
        'form': form, 'cancelar_url': f'/liga/rol/?j={partido.jornada.numero}'})


# ------------------------------------------------------------------ cédula arbitral (RF-08)
@rol_requerido()
def cedula(request, pk):
    partido = get_object_or_404(
        Partido.objects.select_related('local', 'visitante', 'cancha', 'jornada__torneo'), pk=pk)
    jornada = partido.jornada
    jugadores = (Jugador.objects.filter(equipo_id__in=[partido.local_id, partido.visitante_id])
                 .select_related('equipo').order_by('equipo__nombre', 'dorsal'))
    sancionados = suspensiones_para(jornada)
    bloqueada = jornada.cerrada

    datos = request.POST if (request.method == 'POST' and not bloqueada) else None
    form = ResultadoForm(datos, instance=partido)
    goles = GolFormSet(datos, instance=partido, prefix='goles', jugadores=jugadores)
    tarjetas = TarjetaFormSet(datos, instance=partido, prefix='tarjetas', jugadores=jugadores)

    if datos is not None and form.is_valid() and goles.is_valid() and tarjetas.is_valid():
        suma = {partido.local_id: 0, partido.visitante_id: 0}
        for f in goles.forms:
            c = f.cleaned_data
            if c and not c.get('DELETE') and c.get('jugador'):
                suma[c['jugador'].equipo_id] += c['cantidad']
        c = form.cleaned_data
        if suma[partido.local_id] > c['goles_local'] or suma[partido.visitante_id] > c['goles_visitante']:
            messages.error(request, 'Los goles de los goleadores superan el marcador capturado de su equipo.')
        else:
            with transaction.atomic():
                p = form.save(commit=False)
                p.jugado = True
                p.save()
                goles.save()
                tarjetas.save()
            messages.success(request, 'Cédula guardada. La tabla de posiciones y las sanciones se actualizaron.')
            return redirect(f'/liga/rol/?j={jornada.numero}')
    elif datos is not None:
        messages.error(request, 'Revisa los datos marcados en la cédula.')

    return render(request, 'liga/cedula.html', {
        'partido': partido, 'form': form, 'goles': goles, 'tarjetas': tarjetas, 'bloqueada': bloqueada,
        'sancionados': sorted(sancionados.values(), key=lambda s: (s[0].equipo.nombre, s[0].dorsal)),
    })


@rol_requerido()
@require_POST
def jornada_cerrar(request, pk):
    jornada = get_object_or_404(Jornada, pk=pk)
    faltan = jornada.partidos.filter(jugado=False).count()
    if faltan:
        messages.error(request, f'No se puede cerrar: faltan {faltan} cédula(s) por capturar.')
    else:
        jornada.cerrada = True
        jornada.save(update_fields=['cerrada'])
        messages.success(request, f'Jornada {jornada.numero} cerrada. Tabla y sanciones recalculadas.')
    return redirect(f'/liga/rol/?j={jornada.numero}')


@rol_requerido()
@require_POST
def jornada_reabrir(request, pk):
    jornada = get_object_or_404(Jornada, pk=pk)
    jornada.cerrada = False
    jornada.save(update_fields=['cerrada'])
    messages.success(request, f'Jornada {jornada.numero} reabierta para corregir cédulas.')
    return redirect(f'/liga/rol/?j={jornada.numero}')


# ------------------------------------------------------------------ tabla y sanciones (RF-09)
@login_required
def tabla(request):
    torneo = torneo_actual()
    return render(request, 'liga/tabla.html', {
        'torneo': torneo,
        'filas': tabla_posiciones(torneo) if torneo else [],
        'goleadores': goleadores(torneo) if torneo else [],
    })


@login_required
def sanciones(request):
    torneo = torneo_actual()
    jornadas = list(torneo.jornadas.all()) if torneo else []
    elegida = None
    if request.GET.get('j', '').isdigit():
        elegida = next((j for j in jornadas if j.numero == int(request.GET['j'])), None)
    elegida = elegida or proxima_jornada(torneo)
    lista = []
    if elegida:
        lista = sorted(suspensiones_para(elegida).values(), key=lambda s: (s[0].equipo.nombre, s[0].dorsal))
        if request.user.es_delegado:
            lista = [s for s in lista if s[0].equipo.delegado_id == request.user.pk]
    return render(request, 'liga/sanciones.html', {'torneo': torneo, 'jornadas': jornadas, 'jornada': elegida,
                                                   'lista': lista})
