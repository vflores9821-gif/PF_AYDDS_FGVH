from django.urls import path

from . import views

app_name = 'tienda'

urlpatterns = [
    path('cobrar/', views.pos, name='pos'),
    path('ticket/<int:pk>/', views.ticket, name='ticket'),
    path('caja/', views.caja, name='caja'),
    path('rentas/', views.rentas, name='rentas'),
    path('rentas/<int:pk>/devolver/', views.devolver, name='devolver'),
    path('inventario/', views.inventario, name='inventario'),
    path('inventario/nuevo/', views.producto_form, name='producto_nuevo'),
    path('inventario/<int:pk>/editar/', views.producto_form, name='producto_editar'),
    path('inventario/<int:pk>/baja/', views.producto_baja, name='producto_baja'),
    path('inventario/<int:pk>/eliminar/', views.producto_eliminar, name='producto_eliminar'),
    path('reportes/', views.reporte, name='reportes'),
]
