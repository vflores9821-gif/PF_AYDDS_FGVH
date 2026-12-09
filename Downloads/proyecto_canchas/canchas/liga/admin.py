from django.contrib import admin

from . import models

for modelo in (models.Cancha, models.Equipo, models.Jugador, models.Personal, models.Torneo,
               models.Jornada, models.Partido, models.Gol, models.Tarjeta):
    admin.site.register(modelo)
