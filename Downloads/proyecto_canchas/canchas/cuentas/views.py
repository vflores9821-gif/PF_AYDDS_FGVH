from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .decorators import rol_requerido
from .forms import UsuarioForm
from .models import Usuario


@login_required
def inicio(request):
    u = request.user
    if u.es_admin:
        return redirect('liga:tablero')
    if u.es_tienda:
        return redirect('tienda:pos')
    return redirect('liga:portal')


@rol_requerido()
def usuarios_lista(request):
    q = request.GET.get('q', '').strip()
    rol = request.GET.get('rol', '')
    usuarios = Usuario.objects.order_by('first_name')
    if q:
        usuarios = usuarios.filter(
            Q(codigo__icontains=q) | Q(first_name__icontains=q) | Q(username__icontains=q) | Q(email__icontains=q))
    if rol:
        usuarios = usuarios.filter(rol=rol)
    return render(request, 'cuentas/usuarios.html', {
        'usuarios': usuarios, 'q': q, 'rol': rol, 'roles': Usuario.Rol.choices,
    })


def _avisar_obligatorios(request, form):
    faltan = any(e.code == 'required' for errs in form.errors.as_data().values() for e in errs)
    if faltan:
        messages.error(request, 'Todos los campos obligatorios deben ser completados.')


@rol_requerido()
def usuario_form(request, pk=None):
    usuario = get_object_or_404(Usuario, pk=pk) if pk else None
    propio = bool(usuario and usuario.pk == request.user.pk)
    form = UsuarioForm(request.POST or None, instance=usuario, editando_propio=propio)
    if request.method == 'POST':
        if form.is_valid():
            guardado = form.save()
            messages.success(request, f'Usuario {guardado.nombre} guardado correctamente.')
            return redirect('cuentas:usuarios')
        _avisar_obligatorios(request, form)
    return render(request, 'formulario.html', {
        'titulo': 'Editar usuario' if usuario else 'Registrar usuario',
        'form': form, 'cancelar': 'cuentas:usuarios', 'boton': 'Guardar',
    })


@rol_requerido()
def usuario_eliminar(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk)
    if usuario.pk == request.user.pk or usuario.is_superuser:
        messages.error(request, 'Esta cuenta no se puede eliminar.')
        return redirect('cuentas:usuarios')
    if request.method == 'POST':
        try:
            usuario.delete()
            messages.success(request, 'Usuario eliminado.')
        except ProtectedError:
            messages.error(request, 'El usuario tiene registros ligados (por ejemplo un equipo). '
                                    'Desactiva su cuenta o reasigna el equipo primero.')
        return redirect('cuentas:usuarios')
    return render(request, 'confirmar.html', {
        'mensaje': f'¿Eliminar a {usuario.nombre} ({usuario.codigo})? Esta acción no se puede deshacer.',
        'cancelar': 'cuentas:usuarios',
    })
