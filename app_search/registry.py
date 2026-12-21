from dataclasses import dataclass, field as dc_field
from typing import Callable, Any


# ===================================================================
# Операторы по типам полей
# ===================================================================

OPERATORS_BY_TYPE = {
    'str':  ['icontains', 'iexact', 'istartswith', 'exact', 'isnull'],
    'int':  ['exact', 'gt', 'lt', 'gte', 'lte', 'isnull'],
    'date': ['exact', 'gt', 'lt', 'gte', 'lte', 'isnull'],
    'bool': ['exact'],
    'fk':   ['exact', 'in', 'isnull'],
}

OPERATOR_LABELS = {
    'exact':       '=',
    'iexact':      '= (без учёта регистра)',
    'icontains':   'содержит',
    'istartswith': 'начинается с',
    'gt':          '>',
    'lt':          '<',
    'gte':         '>=',
    'lte':         '<=',
    'in':          'в списке (через запятую)',
    'isnull':      'пусто / не пусто',
}

ISNULL_CHOICES = [
    ('1', 'пусто'),
    ('0', 'не пусто'),
]


@dataclass
class SearchField:
    """Описание одного поля сущности поиска."""
    name: str
    label: str
    lookup: str
    field_type: str
    choices: list | None = None
    choices_queryset: Callable | None = None
    operators: list[str] | None = None
    is_column: bool = True
    is_filter: bool = True
    help_text: str = ''


@dataclass
class SearchEntity:
    """Описание сущности поиска (модель + поля)."""
    key: str
    label: str
    group: str
    model: Any
    fields: list[SearchField] = dc_field(default_factory=list)
    base_queryset: Callable | None = None
    select_related: tuple = ()
    prefetch_related: tuple = ()
    default_columns: tuple = ()

    @property
    def fields_by_name(self):
        return {f.name: f for f in self.fields}

    def get_operators(self, field_name):
        f = self.fields_by_name.get(field_name)
        if not f:
            return []
        if f.operators is not None:
            return f.operators
        return OPERATORS_BY_TYPE.get(f.field_type, ['exact'])

    def get_operator_choices(self, field_name):
        return [(op, OPERATOR_LABELS.get(op, op))
                for op in self.get_operators(field_name)]


# ===================================================================
# Глобальный реестр
# ===================================================================

REGISTRY: dict[str, SearchEntity] = {}


def register(entity: SearchEntity):
    """Регистрирует сущность в глобальном реестре."""
    REGISTRY[entity.key] = entity
    return entity


def get_entity(key):
    return REGISTRY.get(key)


def all_entities():
    return list(REGISTRY.values())


def entities_by_group():
    """Список (group, [entity, ...]) для группировки в select."""
    groups = {}
    for e in REGISTRY.values():
        groups.setdefault(e.group, []).append(e)
    return list(groups.items())