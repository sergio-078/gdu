from django import template

register = template.Library()


@register.simple_tag
def crumb_url(crumb):
    """
    Возвращает URL элемента крошек.
    crumb — dict {'name': ..., 'url': ...} или объект с атрибутом url.
    """
    if isinstance(crumb, dict):
        return crumb.get('url') or '#'
    return getattr(crumb, 'url', '') or '#'


# @register.inclusion_tag('breadcrumbs.html', takes_context=True)
# def breadcrumbs(context, items=None):
#     """
#     Использование:
#         {% breadcrumbs %}                      — берёт context['breadcrumbs']
#         {% breadcrumbs items=my_items %}       — явный список [(label, url_or_None), ...]
#     """
#     if items is None:
#         items = context.get('breadcrumbs', [])
#     return {'breadcrumbs': items}
