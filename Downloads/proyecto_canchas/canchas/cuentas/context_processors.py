from django.conf import settings


def liga(request):
    return {'NOMBRE_LIGA': settings.NOMBRE_LIGA}
