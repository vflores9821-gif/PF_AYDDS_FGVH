from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def activo(context, *nombres):
    """Devuelve 'activo' si la vista actual está entre los nombres dados (para el menú)."""
    match = getattr(context.get('request'), 'resolver_match', None)
    return 'activo' if match and match.url_name in nombres else ''


@register.filter
def pesos(valor):
    try:
        return '${:,.2f}'.format(float(valor))
    except (TypeError, ValueError):
        return valor
