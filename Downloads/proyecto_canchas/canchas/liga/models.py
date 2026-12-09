import datetime

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models

MAX_JUGADORES = 15
solo_imagenes = FileExtensionValidator(['png', 'jpg', 'jpeg'], message='Sube la imagen en formato PNG o JPG.')


def minutos(hora):
    return hora.hour * 60 + hora.minute


class Cancha(models.Model):
    class Estado(models.TextChoices):
        DISPONIBLE = 'DISPONIBLE', 'Disponible'
        MANTENIMIENTO = 'MANTENIMIENTO', 'Mantenimiento'

    nombre = models.CharField(max_length=40, unique=True)
    estado = models.CharField(max_length=15, choices=Estado.choices, default=Estado.DISPONIBLE)
    hora_apertura = models.TimeField('abre', default=datetime.time(16, 0))
    hora_cierre = models.TimeField('cierra', default=datetime.time(23, 0))
    notas = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['nombre']

    def clean(self):
        if self.hora_apertura and self.hora_cierre and self.hora_apertura >= self.hora_cierre:
            raise ValidationError('La hora de cierre debe ser posterior a la de apertura.')

    @property
    def disponible(self):
        return self.estado == self.Estado.DISPONIBLE

    def __str__(self):
        return self.nombre


class Equipo(models.Model):
    nombre = models.CharField(max_length=60, unique=True)
    escudo = models.ImageField(upload_to='escudos/', blank=True, validators=[solo_imagenes])
    delegado = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='equipo',
                                    limit_choices_to={'rol': 'DELEGADO'})
    activo = models.BooleanField('en el torneo', default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nombre']

    def clean(self):
        if self.delegado_id and self.delegado.rol != 'DELEGADO':
            raise ValidationError({'delegado': 'El delegado debe tener el rol de Encargado de equipo.'})

    @property
    def plazas(self):
        return MAX_JUGADORES - self.jugadores.count()

    def __str__(self):
        return self.nombre


class Jugador(models.Model):
    equipo = models.ForeignKey(Equipo, on_delete=models.CASCADE, related_name='jugadores')
    nombre = models.CharField(max_length=80)
    dorsal = models.PositiveSmallIntegerField(validators=[MinValueValidator(0), MaxValueValidator(99)])
    identificacion = models.ImageField('identificación', upload_to='identificaciones/', blank=True,
                                       validators=[solo_imagenes])
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['dorsal']
        verbose_name_plural = 'jugadores'
        constraints = [models.UniqueConstraint(fields=['equipo', 'dorsal'], name='dorsal_unico_por_equipo')]

    def clean(self):
        if self.equipo_id and self._state.adding and self.equipo.jugadores.count() >= MAX_JUGADORES:
            raise ValidationError(f'Error: Ha alcanzado el límite máximo de {MAX_JUGADORES} jugadores por equipo.')

    def __str__(self):
        return f'#{self.dorsal} {self.nombre}'


class Personal(models.Model):
    class Tipo(models.TextChoices):
        ARBITRO = 'ARBITRO', 'Árbitro'
        CRONO = 'CRONO', 'Cronometrista'

    nombre = models.CharField(max_length=80)
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    telefono = models.CharField('teléfono', max_length=20, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['tipo', 'nombre']
        verbose_name_plural = 'personal'

    def __str__(self):
        return self.nombre


class Torneo(models.Model):
    nombre = models.CharField(max_length=80)
    activo = models.BooleanField(default=True)
    duracion_min = models.PositiveSmallIntegerField('duración de cada partido (min)', default=60)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']

    def __str__(self):
        return self.nombre


class Jornada(models.Model):
    torneo = models.ForeignKey(Torneo, on_delete=models.CASCADE, related_name='jornadas')
    numero = models.PositiveSmallIntegerField()
    fecha = models.DateField()
    cerrada = models.BooleanField(default=False)

    class Meta:
        ordering = ['numero']
        constraints = [models.UniqueConstraint(fields=['torneo', 'numero'], name='jornada_unica_por_torneo')]

    def __str__(self):
        return f'Jornada {self.numero}'


class Partido(models.Model):
    jornada = models.ForeignKey(Jornada, on_delete=models.CASCADE, related_name='partidos')
    local = models.ForeignKey(Equipo, on_delete=models.PROTECT, related_name='partidos_local')
    visitante = models.ForeignKey(Equipo, on_delete=models.PROTECT, related_name='partidos_visitante')
    cancha = models.ForeignKey(Cancha, on_delete=models.PROTECT, related_name='partidos')
    fecha = models.DateField()
    hora = models.TimeField()
    arbitro = models.ForeignKey(Personal, null=True, blank=True, on_delete=models.SET_NULL, related_name='+',
                                limit_choices_to={'tipo': 'ARBITRO'})
    crono = models.ForeignKey(Personal, null=True, blank=True, on_delete=models.SET_NULL, related_name='+',
                              limit_choices_to={'tipo': 'CRONO'}, verbose_name='cronometrista')
    goles_local = models.PositiveSmallIntegerField(null=True, blank=True)
    goles_visitante = models.PositiveSmallIntegerField(null=True, blank=True)
    jugado = models.BooleanField(default=False)

    class Meta:
        ordering = ['fecha', 'hora', 'cancha__nombre']

    def clean(self):
        if self.local_id and self.local_id == self.visitante_id:
            raise ValidationError('Un equipo no puede jugar contra sí mismo.')
        if not (self.cancha_id and self.fecha and self.hora):
            return
        duracion = self.jornada.torneo.duracion_min
        cancha = self.cancha
        if not cancha.disponible:
            raise ValidationError(f'{cancha.nombre} está en mantenimiento y no admite partidos.')
        if self.hora < cancha.hora_apertura or minutos(self.hora) + duracion > minutos(cancha.hora_cierre):
            raise ValidationError(
                f'El horario queda fuera del servicio de {cancha.nombre} '
                f'({cancha.hora_apertura:%H:%M} a {cancha.hora_cierre:%H:%M}).')
        if self.arbitro_id and self.arbitro_id == self.crono_id:
            raise ValidationError('El árbitro y el cronometrista deben ser personas distintas.')

        mismos = Partido.objects.filter(fecha=self.fecha).exclude(pk=self.pk)
        for otro in mismos:
            if abs(minutos(otro.hora) - minutos(self.hora)) >= duracion:
                continue  # no se traslapan
            if otro.cancha_id == self.cancha_id:
                raise ValidationError(f'{cancha.nombre} ya tiene un partido a las {otro.hora:%H:%M}.')
            if {self.local_id, self.visitante_id} & {otro.local_id, otro.visitante_id}:
                raise ValidationError('Uno de los equipos ya tiene partido en ese horario.')
            ocupados = {otro.arbitro_id, otro.crono_id} - {None}
            if {self.arbitro_id, self.crono_id} & ocupados:
                raise ValidationError('El usuario ya cuenta con un servicio asignado en dicho horario.')

    @property
    def marcador(self):
        if not self.jugado:
            return '—'
        return f'{self.goles_local} – {self.goles_visitante}'

    def __str__(self):
        return f'{self.local} vs {self.visitante}'


class Gol(models.Model):
    partido = models.ForeignKey(Partido, on_delete=models.CASCADE, related_name='goles')
    jugador = models.ForeignKey(Jugador, on_delete=models.CASCADE, related_name='goles')
    cantidad = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(20)])


class Tarjeta(models.Model):
    class Tipo(models.TextChoices):
        AMARILLA = 'AMARILLA', 'Amarilla'
        ROJA = 'ROJA', 'Roja directa'

    partido = models.ForeignKey(Partido, on_delete=models.CASCADE, related_name='tarjetas')
    jugador = models.ForeignKey(Jugador, on_delete=models.CASCADE, related_name='tarjetas')
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
