from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


class IdCorreoOUsuarioBackend(ModelBackend):
    """Permite entrar con nombre de usuario, ID o correo."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None
        Usuario = get_user_model()
        usuario = Usuario.objects.filter(
            Q(username__iexact=username) | Q(codigo__iexact=username) | Q(email__iexact=username)
        ).first()
        if usuario is None:
            Usuario().set_password(password)  # iguala tiempos de respuesta
            return None
        if usuario.check_password(password) and self.user_can_authenticate(usuario):
            return usuario
        return None
