from django.urls import path

from . import views

app_name = 'liga'

urlpatterns = [
    path('tablero/', views.tablero, name='tablero'),
    path('canchas/', views.canchas_lista, name='canchas'),
    path('canchas/nueva/', views.cancha_form, name='cancha_nueva'),
    path('canchas/<int:pk>/editar/', views.cancha_form, name='cancha_editar'),
    path('canchas/<int:pk>/estado/', views.cancha_estado, name='cancha_estado'),
    path('canchas/<int:pk>/eliminar/', views.cancha_eliminar, name='cancha_eliminar'),
    path('canchas/<int:pk>/disponibilidad/', views.cancha_disponibilidad, name='cancha_disponibilidad'),
    path('personal/', views.personal_lista, name='personal'),
    path('personal/nuevo/', views.personal_form, name='personal_nuevo'),
    path('personal/<int:pk>/editar/', views.personal_form, name='personal_editar'),
    path('personal/<int:pk>/eliminar/', views.personal_eliminar, name='personal_eliminar'),
    path('equipos/', views.equipos_lista, name='equipos'),
    path('equipos/nuevo/', views.equipo_form, name='equipo_nuevo'),
    path('equipos/<int:pk>/', views.equipo_detalle, name='equipo_detalle'),
    path('equipos/<int:pk>/editar/', views.equipo_form, name='equipo_editar'),
    path('equipos/<int:pk>/alta-baja/', views.equipo_alta_baja, name='equipo_alta_baja'),
    path('equipos/<int:pk>/eliminar/', views.equipo_eliminar, name='equipo_eliminar'),
    path('equipos/<int:equipo_id>/jugadores/nuevo/', views.jugador_form, name='jugador_nuevo'),
    path('jugadores/<int:pk>/editar/', views.jugador_form, name='jugador_editar'),
    path('jugadores/<int:pk>/eliminar/', views.jugador_eliminar, name='jugador_eliminar'),
    path('mi-equipo/', views.portal, name='portal'),
    path('rol/', views.rol, name='rol'),
    path('rol/generar/', views.generar_rol_vista, name='generar_rol'),
    path('partidos/<int:pk>/programar/', views.partido_editar, name='partido_editar'),
    path('partidos/<int:pk>/cedula/', views.cedula, name='cedula'),
    path('jornadas/<int:pk>/cerrar/', views.jornada_cerrar, name='jornada_cerrar'),
    path('jornadas/<int:pk>/reabrir/', views.jornada_reabrir, name='jornada_reabrir'),
    path('tabla/', views.tabla, name='tabla'),
    path('sanciones/', views.sanciones, name='sanciones'),
]
