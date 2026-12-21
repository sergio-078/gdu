from app_search.registry import SearchEntity, SearchField, register
from app_units.models import EquipmentItem

from app_dictionary.models import (
    Type, Equipment, EquipmentModification, Manufacturer,
    LocationType, TelecomBox, Room, Building, Area,
    DivisionCompany, DivisionUS, Partner,
)


def _fk_choices(model, name_field='name', order='name'):
    return lambda: list(
        model.objects.filter(is_active=True).order_by(order)
        .values_list('id', name_field)
    )


register(SearchEntity(
    key='equipment',
    label='Оборудование',
    group='Оборудование',
    model=EquipmentItem,
    select_related=(
        'item_type', 'equipment', 'modification', 'manufacturer',
        'location_type', 'telecom_box', 'room', 'building', 'area',
        'responsible_division_company', 'responsible_division_us', 'responsible_partner',
    ),
    fields=[
        SearchField('item_type', 'Тип оборудования', 'item_type', 'fk',
                    choices_queryset=_fk_choices(Type)),
        SearchField('equipment', 'Модель оборудования', 'equipment', 'fk',
                    choices_queryset=_fk_choices(Equipment)),
        SearchField('modification', 'Модификация', 'modification', 'fk',
                    choices_queryset=_fk_choices(EquipmentModification)),
        SearchField('serial_number', 'Серийный номер', 'serial_number', 'str'),
        SearchField('inventory_number', 'Инвентарный номер', 'inventory_number', 'str'),
        SearchField('manufacturer', 'Изготовитель', 'manufacturer', 'fk',
                    choices_queryset=_fk_choices(Manufacturer)),
        SearchField('manufacture_date', 'Дата изготовления', 'manufacture_date', 'date'),
        SearchField('commissioning_date', 'Дата ввода в эксплуатацию', 'commissioning_date', 'date'),
        SearchField('location_type', 'Тип места установки', 'location_type', 'fk',
                    choices_queryset=_fk_choices(LocationType)),
        SearchField('telecom_box', 'ТК-шкаф', 'telecom_box', 'fk',
                    choices_queryset=_fk_choices(TelecomBox)),
        SearchField('room', 'Помещение', 'room', 'fk',
                    choices_queryset=_fk_choices(Room)),
        SearchField('building', 'Здание', 'building', 'fk',
                    choices_queryset=_fk_choices(Building)),
        SearchField('area', 'Площадка', 'area', 'fk',
                    choices_queryset=_fk_choices(Area)),
        SearchField('location_note', 'Уточнение места установки', 'location_note', 'str'),
        SearchField('responsible_division_company', 'Ответственный: Подразделение Общества',
                    'responsible_division_company', 'fk',
                    choices_queryset=_fk_choices(DivisionCompany)),
        SearchField('responsible_division_us', 'Ответственный: Подразделение УС',
                    'responsible_division_us', 'fk',
                    choices_queryset=_fk_choices(DivisionUS)),
        SearchField('responsible_partner', 'Ответственный: Контрагент',
                    'responsible_partner', 'fk',
                    choices_queryset=_fk_choices(Partner)),
        SearchField('is_active', 'Активен', 'is_active', 'bool'),
        SearchField('comment', 'Примечание', 'comment', 'str'),
    ],
    default_columns=('item_type', 'equipment', 'serial_number',
                     'location_type', 'responsible_division_us'),
))
