from app_search.registry import SearchEntity, SearchField, register
from app_dictionary.models import (
    TerritorialSubject, TerritorialRegion, Territory, Area, Building, Room, TelecomBox,
    Country, Manufacturer, Type, Equipment, EquipmentModification,
    LocationType, PortType, PowerVoltage,
    Service, ServiceViolation, WorkType,
    DivisionCompany, DivisionUS, Partner,
    Role, PostUser, UserDictionary,
)


# --- вспомогательная фабрика простых справочников (name, is_active, comment) ---
def _simple_dict(key, label, model, group='Справочники'):
    return SearchEntity(
        key=key, label=label, group=group, model=model,
        fields=[
            SearchField('name', 'Наименование', 'name', 'str'),
            SearchField('is_active', 'Активен', 'is_active', 'bool'),
            SearchField('comment', 'Примечание', 'comment', 'str', is_column=True),
        ],
        default_columns=('name', 'is_active'),
    )


# --- Месторасположение (иерархические) ---

register(SearchEntity(
    key='dict_territorial_subject', label='Субъект территории',
    group='Справочники: Месторасположение', model=TerritorialSubject,
    fields=[
        SearchField('name', 'Наименование', 'name', 'str'),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
    ],
    default_columns=('name', 'is_active'),
))

register(SearchEntity(
    key='dict_territorial_region', label='Регион территории',
    group='Справочники: Месторасположение', model=TerritorialRegion,
    select_related=('territorial_subject',),
    fields=[
        SearchField('name', 'Наименование', 'name', 'str'),
        SearchField('territorial_subject', 'Субъект территории',
                    'territorial_subject', 'fk',
                    choices_queryset=lambda: list(
                        TerritorialSubject.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
    ],
    default_columns=('name', 'territorial_subject', 'is_active'),
))

register(SearchEntity(
    key='dict_territory', label='Территория',
    group='Справочники: Месторасположение', model=Territory,
    select_related=('territorial_region',),
    fields=[
        SearchField('name', 'Наименование', 'name', 'str'),
        SearchField('territorial_region', 'Регион территории',
                    'territorial_region', 'fk',
                    choices_queryset=lambda: list(
                        TerritorialRegion.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
    ],
    default_columns=('name', 'territorial_region', 'is_active'),
))

register(SearchEntity(
    key='dict_area', label='Площадка',
    group='Справочники: Месторасположение', model=Area,
    select_related=('territory',),
    fields=[
        SearchField('name', 'Наименование', 'name', 'str'),
        SearchField('territory', 'Территория', 'territory', 'fk',
                    choices_queryset=lambda: list(
                        Territory.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
    ],
    default_columns=('name', 'territory', 'is_active'),
))

register(SearchEntity(
    key='dict_building', label='Здание',
    group='Справочники: Месторасположение', model=Building,
    select_related=('area',),
    fields=[
        SearchField('name', 'Наименование', 'name', 'str'),
        SearchField('area', 'Площадка', 'area', 'fk',
                    choices_queryset=lambda: list(
                        Area.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
    ],
    default_columns=('name', 'area', 'is_active'),
))

register(SearchEntity(
    key='dict_room', label='Помещение',
    group='Справочники: Месторасположение', model=Room,
    select_related=('building',),
    fields=[
        SearchField('name', 'Наименование', 'name', 'str'),
        SearchField('building', 'Здание', 'building', 'fk',
                    choices_queryset=lambda: list(
                        Building.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
    ],
    default_columns=('name', 'building', 'is_active'),
))

register(SearchEntity(
    key='dict_telecom_box', label='ТК-шкаф',
    group='Справочники: Месторасположение', model=TelecomBox,
    select_related=('room',),
    fields=[
        SearchField('name', 'Наименование', 'name', 'str'),
        SearchField('room', 'Помещение', 'room', 'fk',
                    choices_queryset=lambda: list(
                        Room.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
    ],
    default_columns=('name', 'room', 'is_active'),
))

register(SearchEntity(
    key='dict_location_type', label='Тип места установки',
    group='Справочники: Месторасположение', model=LocationType,
    fields=[
        SearchField('name', 'Наименование', 'name', 'str'),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
    ],
    default_columns=('name', 'is_active'),
))


# --- Оборудование (справочники) ---

register(_simple_dict('dict_country', 'Страна производителя', Country))
register(_simple_dict('dict_manufacturer', 'Производитель оборудования', Manufacturer))
register(_simple_dict('dict_type', 'Тип оборудования', Type))
register(_simple_dict('dict_port_type', 'Тип порта', PortType))
register(_simple_dict('dict_power_voltage', 'Напряжение БП', PowerVoltage))


register(SearchEntity(
    key='dict_equipment', label='Модель оборудования',
    group='Справочники: Оборудование', model=Equipment,
    select_related=('type', 'vendor'),
    fields=[
        SearchField('name', 'Наименование', 'name', 'str'),
        SearchField('type', 'Тип оборудования', 'type', 'fk',
                    choices_queryset=lambda: list(
                        Type.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('vendor', 'Производитель', 'vendor', 'fk',
                    choices_queryset=lambda: list(
                        Manufacturer.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
        SearchField('comment', 'Примечание', 'comment', 'str'),
    ],
    default_columns=('name', 'type', 'vendor', 'is_active'),
))


register(SearchEntity(
    key='dict_equipment_modification', label='Модификация оборудования',
    group='Справочники: Оборудование', model=EquipmentModification,
    select_related=('equipment',),
    fields=[
        SearchField('name', 'Наименование', 'name', 'str'),
        SearchField('equipment', 'Модель оборудования', 'equipment', 'fk',
                    choices_queryset=lambda: list(
                        Equipment.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
        SearchField('comment', 'Примечание', 'comment', 'str'),
    ],
    default_columns=('name', 'equipment', 'is_active'),
))


# --- Сервисы ---

register(_simple_dict('dict_service', 'Сервис', Service, group='Справочники: Сервисы'))
register(_simple_dict('dict_service_violation', 'Нарушение сервиса', ServiceViolation, group='Справочники: Сервисы'))
register(_simple_dict('dict_work_type', 'Вид работы', WorkType, group='Справочники: Сервисы'))


# --- Зоны ответственности ---

register(_simple_dict('dict_division_company', 'Подразделение Общества', DivisionCompany, group='Справочники: Зоны ответственности'))
register(_simple_dict('dict_division_us', 'Подразделение УС', DivisionUS, group='Справочники: Зоны ответственности'))
register(_simple_dict('dict_partner', 'Контрагент', Partner, group='Справочники: Зоны ответственности'))


# --- Сотрудники ---

register(_simple_dict('dict_role', 'Роль сотрудника', Role, group='Справочники: Сотрудники'))
register(_simple_dict('dict_post_user', 'Должность', PostUser, group='Справочники: Сотрудники'))


register(SearchEntity(
    key='dict_user', label='Сотрудник', group='Справочники: Сотрудники',
    model=UserDictionary,
    select_related=('role', 'post', 'division'),
    fields=[
        SearchField('name', 'ФИО', 'name', 'str'),
        SearchField('account', 'Учётная запись', 'account', 'str'),
        SearchField('role', 'Роль', 'role', 'fk',
                    choices_queryset=lambda: list(
                        Role.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('post', 'Должность', 'post', 'fk',
                    choices_queryset=lambda: list(
                        PostUser.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('division', 'Подразделение', 'division', 'fk',
                    choices_queryset=lambda: list(
                        DivisionUS.objects.filter(is_active=True)
                        .order_by('name').values_list('id', 'name')
                    )),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
    ],
    default_columns=('name', 'account', 'role', 'division', 'is_active'),
))
