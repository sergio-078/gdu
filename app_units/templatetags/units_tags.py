from django import template

register = template.Library()


@register.filter
def get(obj, key):
    """Достаёт значение из словаря по ключу: {{ dict|get:key }}."""
    try:
        return obj.get(key)
    except AttributeError:
        return None