from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from simple_history.models import HistoricalRecords

from app_dictionary.models import (
    Equipment, Manufacturer, TelecomBox, Room, Building, Area,
    DivisionCompany, DivisionUS, Partner,
    PortType, PowerVoltage, EquipmentModification, LocationType, Type,
)

from .constants import UNKNOWN_DATE, is_unknown_date


# ===================================================================
# Миксин: «ровно один из трёх» FK зоны ответственности
# ===================================================================

class ResponsibilityMixin(models.Model):
    """
    Зона эксплуатационной ответственности: не более одной из трёх сущностей.
    Используется в EquipmentItem и MovementHistory.
    """
    responsible_division_company = models.ForeignKey(
        DivisionCompany, on_delete=models.PROTECT,
        related_name='%(class)s_responsibility',
        verbose_name='Подразделение Общества',
        null=True, blank=True,
    )
    responsible_division_us = models.ForeignKey(
        DivisionUS, on_delete=models.PROTECT,
        related_name='%(class)s_responsibility',
        verbose_name='Подразделение УС',
        null=True, blank=True,
    )
    responsible_partner = models.ForeignKey(
        Partner, on_delete=models.PROTECT,
        related_name='%(class)s_responsibility',
        verbose_name='Контрагент',
        null=True, blank=True,
    )

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        filled = [
            self.responsible_division_company_id,
            self.responsible_division_us_id,
            self.responsible_partner_id,
        ]
        if sum(1 for x in filled if x) > 1:
            raise ValidationError(
                'Зона ответственности должна быть указана не более чем одним способом: '
                'Подразделение Общества ИЛИ Подразделение УС ИЛИ Контрагент.'
            )

    @property
    def responsibility_display(self):
        if self.responsible_division_company_id:
            return f'Подразделение Общества: {self.responsible_division_company}'
        if self.responsible_division_us_id:
            return f'Подразделение УС: {self.responsible_division_us}'
        if self.responsible_partner_id:
            return f'Контрагент: {self.responsible_partner}'
        return '—'


# ===================================================================
# Общий предок всего оборудования (MTI)
# ===================================================================

class EquipmentItem(ResponsibilityMixin, models.Model):
    """
    Базовые поля для ВСЕХ типов оборудования (коммутатор, маршрутизатор,
    АТС, РРС, ...). Специфичные поля — в моделях-наследниках (Switch, Router, ...).

    Тип единицы оборудования определяется полем `item_type` (FK → Type).
    Класс-наследник обязан соответствовать `item_type.code` (см. clean()).
    """
    item_type = models.ForeignKey(
        Type, on_delete=models.PROTECT,
        related_name='equipment_items',
        verbose_name='Тип оборудования',
    )
    equipment = models.ForeignKey(
        Equipment, on_delete=models.PROTECT,
        related_name='equipment_items',
        verbose_name='Модель оборудования',
    )
    modification = models.ForeignKey(
        EquipmentModification, on_delete=models.PROTECT,
        related_name='equipment_items',
        verbose_name='Модификация', null=True, blank=True,
    )
    manufacturer = models.ForeignKey(
        Manufacturer, on_delete=models.PROTECT,
        related_name='equipment_items',
        verbose_name='Изготовитель',
        null=True,
        blank=True,
    )
    inventory_number = models.CharField(
        'Инвентарный номер', max_length=50, blank=True,
    )
    serial_number = models.CharField(
        'Серийный номер', max_length=100, unique=True,
    )

    # --- место установки ---
    location_type = models.ForeignKey(
        LocationType, on_delete=models.PROTECT,
        related_name='equipment_items', verbose_name='Тип места установки',
    )
    telecom_box = models.ForeignKey(
        TelecomBox, on_delete=models.PROTECT,
        related_name='equipment_items', verbose_name='ТК-шкаф',
        null=True, blank=True,
    )
    room = models.ForeignKey(
        Room, on_delete=models.PROTECT,
        related_name='equipment_items', verbose_name='Помещение',
        null=True, blank=True,
    )
    building = models.ForeignKey(
        Building, on_delete=models.PROTECT,
        related_name='equipment_items', verbose_name='Здание',
        null=True, blank=True,
    )
    area = models.ForeignKey(
        Area, on_delete=models.PROTECT,
        related_name='equipment_items', verbose_name='Площадка',
        null=True, blank=True,
    )
    location_note = models.CharField(
        'Уточнение места установки', max_length=255, blank=True,
        help_text='Например: «Склад ТМЦ, стеллаж 3», «Блок-бокс №1».',
    )

    manufacture_date = models.DateField(
        'Дата изготовления', default=UNKNOWN_DATE,
    )
    commissioning_date = models.DateField(
        'Дата ввода в эксплуатацию', default=UNKNOWN_DATE,
    )

    # --- снимки для истории (заполняются в save()) ---
    location_snapshot = models.CharField(
        'Место установки (снимок)', max_length=500, blank=True,
    )
    responsibility_snapshot = models.CharField(
        'Зона ответственности (снимок)', max_length=255, blank=True,
    )
    ports_snapshot = models.TextField(
        'Порты (снимок)', blank=True,
    )
    power_supplies_snapshot = models.TextField(
        'Блоки питания (снимок)', blank=True,
    )
    movements_snapshot = models.TextField(
        'Перемещения (снимок)', blank=True,
    )

    is_active = models.BooleanField('Активен', default=True)
    comment = models.TextField('Примечание', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Единица оборудования'
        verbose_name_plural = 'Оборудование'
        ordering = ['equipment__name', 'serial_number']
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(telecom_box__isnull=False, room__isnull=True,
                             building__isnull=True, area__isnull=True)
                    | models.Q(telecom_box__isnull=True, room__isnull=False,
                               building__isnull=True, area__isnull=True)
                    | models.Q(telecom_box__isnull=True, room__isnull=True,
                               building__isnull=False, area__isnull=True)
                    | models.Q(telecom_box__isnull=True, room__isnull=True,
                               building__isnull=True, area__isnull=False)
                    | models.Q(telecom_box__isnull=True, room__isnull=True,
                               building__isnull=True, area__isnull=True)
                ),
                name='equipmentitem_single_location_level',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(responsible_division_company__isnull=False,
                             responsible_division_us__isnull=True,
                             responsible_partner__isnull=True)
                    | models.Q(responsible_division_company__isnull=True,
                               responsible_division_us__isnull=False,
                               responsible_partner__isnull=True)
                    | models.Q(responsible_division_company__isnull=True,
                               responsible_division_us__isnull=True,
                               responsible_partner__isnull=False)
                    | models.Q(responsible_division_company__isnull=True,
                               responsible_division_us__isnull=True,
                               responsible_partner__isnull=True)
                ),
                name='equipmentitem_single_responsibility',
            ),
        ]

    def __str__(self):
        base = self.equipment.name if self.equipment_id else '—'
        if self.modification_id:
            base = f'{base} — {self.modification.name}'
        return f'{base} (серийный номер: {self.serial_number})'

    def save(self, *args, **kwargs):
        # Автозаполнение изготовителя
        if not self.manufacturer_id and self.equipment_id:
            self.manufacturer = self.equipment.vendor

        # Автоподстановка item_type
        if not self.item_type_id:
            code = self._meta.model_name
            from app_dictionary.models import Type
            t = Type.objects.filter(code=code).first()
            if t:
                self.item_type = t

        # --- снимки для истории ---
        try:
            self.location_snapshot = self.location_display or ''
        except Exception:
            self.location_snapshot = ''
        try:
            self.responsibility_snapshot = self.responsibility_display or ''
        except Exception:
            self.responsibility_snapshot = ''

        # порты / БП / перемещения — только если pk уже есть (связанные записи)
        if self.pk:
            self.ports_snapshot = self._build_ports_snapshot()
            self.power_supplies_snapshot = self._build_psu_snapshot()
            self.movements_snapshot = self._build_movements_snapshot()
        else:
            # при создании — пусто (связей ещё нет)
            self.ports_snapshot = self.ports_snapshot or ''
            self.power_supplies_snapshot = self.power_supplies_snapshot or ''
            self.movements_snapshot = self.movements_snapshot or ''

        super().save(*args, **kwargs)

    # --- построение снимков ---
    def _build_ports_snapshot(self):
        parts = []
        try:
            for p in self.ports.all().select_related('port_type').order_by('port_type__name', 'number'):
                used = 'занят' if p.is_used else 'свободен'
                parts.append(f'{p.port_type.name}-{p.number} ({used})')
        except Exception:
            pass
        return '; '.join(parts)

    def _build_psu_snapshot(self):
        parts = []
        try:
            for psu in self.power_supplies.all().select_related('voltage').order_by('slot_number'):
                parts.append(f'БП №{psu.slot_number} — {psu.voltage.name}')
        except Exception:
            pass
        return '; '.join(parts)

    def _build_movements_snapshot(self):
        parts = []
        try:
            for m in self.movements.all().order_by('-moved_at')[:5]:
                parts.append(
                    f'{m.moved_at:%d.%m.%Y}: {m.from_location_type.name if m.from_location_type_id else "—"}'
                    f' → {m.to_location_type.name if m.to_location_type_id else "—"}'
                    f' (причина: {m.reason})'
                )
        except Exception:
            pass
        return '; '.join(parts)
    
    def clean(self):
        super().clean()
        # Класс-наследник должен соответствовать item_type.code
        expected_code = self._meta.model_name  # 'switch', 'router', 'ats', 'rrs'
        if self.item_type_id and self.item_type.code != expected_code:
            raise ValidationError({
                'item_type': (
                    f'Для класса {self.__class__.__name__} ожидается тип с кодом '
                    f'«{expected_code}», а выбран «{self.item_type.name}» '
                    f'(код «{self.item_type.code}»).'
                )
            })

    @property
    def manufacture_date_display(self):
        return '— не указана —' if is_unknown_date(self.manufacture_date) \
            else self.manufacture_date.strftime('%d.%m.%Y')

    @property
    def commissioning_date_display(self):
        return '— не указана —' if is_unknown_date(self.commissioning_date) \
            else self.commissioning_date.strftime('%d.%m.%Y')

    @property
    def location_display(self):
        """Человекочитаемое место установки."""
        if self.telecom_box_id:
            parts = [
                self.telecom_box.room.building.area.territory
                    .territorial_region.territorial_subject.name,
                self.telecom_box.room.building.area.territory
                    .territorial_region.name,
                self.telecom_box.room.building.area.territory.name,
                self.telecom_box.room.building.area.name,
                self.telecom_box.room.building.name,
                self.telecom_box.room.name,
                self.telecom_box.name,
            ]
        elif self.room_id:
            parts = [
                self.room.building.area.territory
                    .territorial_region.territorial_subject.name,
                self.room.building.area.territory.territorial_region.name,
                self.room.building.area.territory.name,
                self.room.building.area.name,
                self.room.building.name,
                self.room.name,
            ]
        elif self.building_id:
            parts = [
                self.building.area.territory
                    .territorial_region.territorial_subject.name,
                self.building.area.territory.territorial_region.name,
                self.building.area.territory.name,
                self.building.area.name,
                self.building.name,
            ]
        elif self.area_id:
            parts = [
                self.area.territory.territorial_region
                    .territorial_subject.name,
                self.area.territory.territorial_region.name,
                self.area.territory.name,
                self.area.name,
            ]
        else:
            parts = [self.location_note or '—']
        return ' / '.join(p for p in parts if p)

    @property
    def name_display(self):
        """Наименование оборудования: модель + модификация (если есть)."""
        base = self.equipment.name if self.equipment else ''
        if self.modification_id:
            return f'{base} — {self.modification.name}'
        return base


# ===================================================================
# Коммутатор (первый конкретный тип)
# ===================================================================

class Switch(EquipmentItem):
    """
    Коммутатор. Специфичных полей пока нет — все общие в EquipmentItem.
    При появлении уникальных для коммутатора полей — добавлять сюда.
    """
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Коммутатор'
        verbose_name_plural = 'Оборудование / Коммутаторы'

    def save(self, *args, **kwargs):
        if not self.item_type_id:
            from app_dictionary.models import Type
            switch_type = Type.objects.filter(code='switch').first()
            if switch_type:
                self.item_type = switch_type
        super().save(*args, **kwargs)
        print('Switch.save: self.pk =', self.pk)
        ei = EquipmentItem.objects.get(pk=self.pk)
        print('Switch.save: ei =', ei, type(ei), 'ei.history.count =', ei.history.count())
        ei.save()
        print('Switch.save: after ei.save(), history =', ei.history.count())


# ===================================================================
# Порты (общие для всех типов оборудования)
# ===================================================================

class EquipmentPort(models.Model):
    equipment_item = models.ForeignKey(
        EquipmentItem, on_delete=models.CASCADE,
        related_name='ports', verbose_name='Оборудование',
    )
    port_type = models.ForeignKey(
        PortType, on_delete=models.PROTECT,
        related_name='equipment_ports', verbose_name='Тип порта',
    )
    number = models.CharField('Номер/обозначение', max_length=20)
    is_used = models.BooleanField('Занят', default=False)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords(inherit=True)

    class Meta:
        verbose_name = 'Порт оборудования'
        verbose_name_plural = 'Порты оборудования'
        ordering = ['port_type__name', 'number']
        constraints = [
            models.UniqueConstraint(
                fields=['equipment_item', 'port_type', 'number'],
                name='unique_equipment_port_number_per_type',
            ),
        ]

    def __str__(self):
        return f'{self.port_type.name}-{self.number}'


# ===================================================================
# Блоки питания (общие)
# ===================================================================

class PowerSupplyUnit(models.Model):
    equipment_item = models.ForeignKey(
        EquipmentItem, on_delete=models.CASCADE,
        related_name='power_supplies', verbose_name='Оборудование',
    )
    slot_number = models.PositiveSmallIntegerField('Номер блока питания')
    voltage = models.ForeignKey(
        PowerVoltage, on_delete=models.PROTECT,
        related_name='equipment_power_supplies', verbose_name='Напряжение',
    )
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Блок питания'
        verbose_name_plural = 'Блоки питания оборудования'
        ordering = ['equipment_item', 'slot_number']
        constraints = [
            models.UniqueConstraint(
                fields=['equipment_item', 'slot_number'],
                name='unique_equipment_psu_slot',
            ),
        ]

    def __str__(self):
        return f'БП №{self.slot_number} ({self.voltage.name})'


# ===================================================================
# История перемещений (общая)
# ===================================================================

class MovementHistory(ResponsibilityMixin, models.Model):
    equipment_item = models.ForeignKey(
        EquipmentItem, on_delete=models.CASCADE,
        related_name='movements', verbose_name='Оборудование',
    )
    moved_at = models.DateTimeField('Дата перемещения', default=timezone.now)

    # --- откуда ---
    from_location_type = models.ForeignKey(
        LocationType, on_delete=models.PROTECT,
        related_name='movements_from', verbose_name='Тип прежнего места',
        null=True, blank=True,
    )
    from_telecom_box = models.ForeignKey(
        TelecomBox, on_delete=models.PROTECT,
        related_name='movements_from', verbose_name='ТК-шкаф (откуда)',
        null=True, blank=True,
    )
    from_room = models.ForeignKey(
        Room, on_delete=models.PROTECT,
        related_name='movements_from', verbose_name='Помещение (откуда)',
        null=True, blank=True,
    )
    from_building = models.ForeignKey(
        Building, on_delete=models.PROTECT,
        related_name='movements_from', verbose_name='Здание (откуда)',
        null=True, blank=True,
    )
    from_area = models.ForeignKey(
        Area, on_delete=models.PROTECT,
        related_name='movements_from', verbose_name='Площадка (откуда)',
        null=True, blank=True,
    )
    from_note = models.CharField('Уточнение (откуда)', max_length=255, blank=True)

    # --- куда ---
    to_location_type = models.ForeignKey(
        LocationType, on_delete=models.PROTECT,
        related_name='movements_to', verbose_name='Тип нового места',
    )
    to_telecom_box = models.ForeignKey(
        TelecomBox, on_delete=models.PROTECT,
        related_name='movements_to', verbose_name='ТК-шкаф (куда)',
        null=True, blank=True,
    )
    to_room = models.ForeignKey(
        Room, on_delete=models.PROTECT,
        related_name='movements_to', verbose_name='Помещение (куда)',
        null=True, blank=True,
    )
    to_building = models.ForeignKey(
        Building, on_delete=models.PROTECT,
        related_name='movements_to', verbose_name='Здание (куда)',
        null=True, blank=True,
    )
    to_area = models.ForeignKey(
        Area, on_delete=models.PROTECT,
        related_name='movements_to', verbose_name='Площадка (куда)',
        null=True, blank=True,
    )
    to_note = models.CharField('Уточнение (куда)', max_length=255, blank=True)

    reason = models.TextField('Причина перемещения')
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Перемещение оборудования'
        verbose_name_plural = 'История перемещений оборудования'
        ordering = ['-moved_at']
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(to_telecom_box__isnull=False, to_room__isnull=True,
                             to_building__isnull=True, to_area__isnull=True)
                    | models.Q(to_telecom_box__isnull=True, to_room__isnull=False,
                               to_building__isnull=True, to_area__isnull=True)
                    | models.Q(to_telecom_box__isnull=True, to_room__isnull=True,
                               to_building__isnull=False, to_area__isnull=True)
                    | models.Q(to_telecom_box__isnull=True, to_room__isnull=True,
                               to_building__isnull=True, to_area__isnull=False)
                    | models.Q(to_telecom_box__isnull=True, to_room__isnull=True,
                               to_building__isnull=True, to_area__isnull=True)
                ),
                name='movement_single_to_level',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(from_telecom_box__isnull=False, from_room__isnull=True,
                             from_building__isnull=True, from_area__isnull=True)
                    | models.Q(from_telecom_box__isnull=True, from_room__isnull=False,
                               from_building__isnull=True, from_area__isnull=True)
                    | models.Q(from_telecom_box__isnull=True, from_room__isnull=True,
                               from_building__isnull=False, from_area__isnull=True)
                    | models.Q(from_telecom_box__isnull=True, from_room__isnull=True,
                               from_building__isnull=True, from_area__isnull=False)
                    | models.Q(from_telecom_box__isnull=True, from_room__isnull=True,
                               from_building__isnull=True, from_area__isnull=True)
                ),
                name='movement_single_from_level',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(responsible_division_company__isnull=False,
                             responsible_division_us__isnull=True,
                             responsible_partner__isnull=True)
                    | models.Q(responsible_division_company__isnull=True,
                               responsible_division_us__isnull=False,
                               responsible_partner__isnull=True)
                    | models.Q(responsible_division_company__isnull=True,
                               responsible_division_us__isnull=True,
                               responsible_partner__isnull=False)
                    | models.Q(responsible_division_company__isnull=True,
                               responsible_division_us__isnull=True,
                               responsible_partner__isnull=True)
                ),
                name='movement_single_responsibility',
            ),
        ]

    def __str__(self):
        return (
            f'{self.equipment_item} → '
            f'{self.to_location_type.name} '
            f'({self.moved_at:%d.%m.%Y})'
        )


class Router(EquipmentItem):
    """
    Маршрутизатор. Специфичных полей пока нет — все общие в EquipmentItem.
    При появлении уникальных для маршрутизатора полей — добавлять сюда.
    """
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Маршрутизатор'
        verbose_name_plural = 'Оборудование / Маршрутизаторы'

    def save(self, *args, **kwargs):
        if not self.item_type_id:
            from app_dictionary.models import Type
            router_type = Type.objects.filter(code='router').first()
            if router_type:
                self.item_type = router_type
        super().save(*args, **kwargs)
        # Явный EquipmentItem.save() — simple_history пишет HistoricalEquipmentItem
        EquipmentItem.objects.get(pk=self.pk).save()
