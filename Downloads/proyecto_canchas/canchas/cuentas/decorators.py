from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def rol_requerido(*roles, admin=True):
    """Restringe una vista por rol. El administrador pasa siempre, salvo admin=False."""

    def decorador(vista):
        @wraps(vista)
        @login_required
        def interna(request, *args, **kwargs):
            u = request.user
            if (admin and u.es_admin) or u.rol in roles:
                return vista(request, *args, **kwargs)
            raise PermissionDenied

        return interna

    return decorador
