from django.db import models
from simple_history.models import HistoricalRecords
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator, FileExtensionValidator
from django.utils import timezone
import os

# Create your models here.
class BreadcrumbsMixin:
    """
    Даёт свойство `breadcrumbs` — список объектов от корня до текущей записи.
    Требует, чтобы у модели было поле `name` и (опционально) `parent_field`,
    указывающее имя FK на родителя.

    Пример: для TerritorialRegion parent_field = 'territorial_subject'.
    Для TerritorialSubject parent_field = None (корень).
    """
    parent_field = None  # переопределяется в каждой модели

    @property
    def breadcrumbs(self):
        chain = [self]
        node = self
        while getattr(node, 'parent_field', None):
            parent = getattr(node, node.parent_field, None)
            if parent is None:
                break
            chain.append(parent)
            node = parent
        return list(reversed(chain))

    @property
    def breadcrumb_names(self):
        """Список строк — только наименования."""
        return [obj.name for obj in self.breadcrumbs]

    @property
    def breadcrumb_str(self):
        """Строка вида 'ЯНАО / Губкинский / г.Губкинский'."""
        return ' / '.join(self.breadcrumb_names)


# ====================================================
# СПРАВОЧНИКИ (Dictionary) Местоположение
# ====================================================

class TerritorialSubject(BreadcrumbsMixin, models.Model):
    """Субъекты территорий: ЯНАО, Якутия, Камчатка и др."""
    parent_field = None                      # корень — родителей нет
    name = models.CharField(max_length=30, unique=True, verbose_name="Субъект территории")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Субъект территории"
        verbose_name_plural = "Месторасположение / 1 Субъекты территорий"
        ordering = ['name']
        permissions = [("can_edit_dictionaries", "Может редактировать справочники"),]

    def __str__(self):
        return self.name


class TerritorialRegion(BreadcrumbsMixin, models.Model):
    """Регионы территорий: Губкинский, Ноябрьский, С.-Петербургский, П.-Камчатский, ЧНГКМ, КГПУ и др."""
    parent_field = 'territorial_subject'     # ← FK-имя
    name = models.CharField(max_length=30, unique=True, verbose_name="Регион территории")
    territorial_subject = models.ForeignKey(
        TerritorialSubject,
        on_delete=models.PROTECT,
        related_name='regions',
        verbose_name="Субъект территории",
    )
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Регион территории"
        verbose_name_plural = "Месторасположение / 2 Регионы территорий"
        ordering = ['name']

    def __str__(self):
        return self.name


class Territory(BreadcrumbsMixin, models.Model):
    """Территории: г.Губкинский, г.Ноябрьск, г.С.-Петербург, г.П.-Камчатский, ЧНГКМ, КГПУ, ГГП и др."""
    parent_field = 'territorial_region'
    name = models.CharField(max_length=30, unique=True, verbose_name="Территория")
    territorial_region = models.ForeignKey(
        TerritorialRegion,
        on_delete=models.PROTECT,
        related_name='territories',
        verbose_name="Регион территории",
    )
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Территория"
        verbose_name_plural = "Месторасположение / 3 Территории"
        ordering = ['name']

    def __str__(self):
        return self.name


class Area(BreadcrumbsMixin, models.Model):
    """Площадки: ГГП УКПГ, ГГП УППГ, АБК-1, ГУС, КУ-120 и др."""
    parent_field = 'territory'
    name = models.CharField(max_length=30, unique=True, verbose_name="Площадка")
    territory = models.ForeignKey(
        Territory,
        on_delete=models.PROTECT,
        related_name='areas',
        verbose_name="Территория",
    )
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Площадка"
        verbose_name_plural = "Месторасположение / 4 Площадки"
        ordering = ['name']

    def __str__(self):
        return self.name


class Building(BreadcrumbsMixin, models.Model):
    """Здания: АБК, КПП, ЦТП и т.д. На разных площадках имена могут повторяться."""
    parent_field = 'area'
    name = models.CharField(max_length=50, verbose_name="Здание")   # без unique=True
    area = models.ForeignKey(
        'Area',
        on_delete=models.PROTECT,
        related_name='buildings',
        verbose_name="Площадка",
    )
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Здание"
        verbose_name_plural = "Месторасположение / 5 Здания"
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'area'],
                name='unique_building_name_per_area',
            ),
        ]

    def __str__(self):
        return self.name


class Room(BreadcrumbsMixin, models.Model):
    """Помещения: ЛАЗ, к.1218 и т.д. На разных площадках имена могут повторяться."""
    parent_field = 'building'
    name = models.CharField(max_length=50, verbose_name="Помещение")   # без unique=True
    building = models.ForeignKey(
        'Building',
        on_delete=models.PROTECT,
        related_name='rooms',
        verbose_name="Здание",
    )
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Помещение"
        verbose_name_plural = "Месторасположение / 6 Помещения"
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'building'],
                name='unique_room_name_per_building',
            ),
        ]

    def __str__(self):
        return self.name


class TelecomBox(BreadcrumbsMixin, models.Model):
    """Телекоммуникационные шкафы: ТК 1, ТК 2.1, ТК 1.3 и т.п. На разных площадках имена могут повторяться."""
    parent_field = 'room'
    name = models.CharField(max_length=50, verbose_name="Шкаф")   # без unique=True
    room = models.ForeignKey(
        'Room',
        on_delete=models.PROTECT,
        related_name='telecom_boxs',
        verbose_name="Помещение",
    )
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Шкаф"
        verbose_name_plural = "Месторасположение / 7 Шкафы"
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'room'],
                name='unique_tk_box_name_per_room',
            ),
        ]

    def __str__(self):
        return self.name


# ===================================================================
# Страна (справочник)
# ===================================================================

class Country(BreadcrumbsMixin, models.Model):
    """Страны производителей оборудования"""
    parent_field = None                      # корень — родителей нет
    name = models.CharField(max_length=20, unique=True, verbose_name="Страна производителя")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()
    
    class Meta:
        verbose_name = "Страна производителя"
        verbose_name_plural = "Оборудование / 1 Страны производителей"
        ordering = ['name']
    
    def __str__(self):
        return self.name


# ===================================================================
# Производитель (справочник)
# ===================================================================

class Manufacturer(BreadcrumbsMixin, models.Model):
    """Производители оборудования, привязанные к стране"""
    parent_field = None                      # корень — родителей нет
    name = models.CharField(max_length=50, unique=True, verbose_name="Производитель оборудования")
    name_short = models.CharField(max_length=20, unique=True, verbose_name="Краткое наименование производителя", blank=True, null=True)
    country = models.ForeignKey(
        Country,
        on_delete=models.PROTECT,            # запрет удаления страны, если есть производители
        related_name='manufacturers',        # обратная связь: country.manufacturers.all()
        verbose_name="Страна производителя",
        null=True,                           # если страна может быть не указана
        blank=True,
    )
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()
    
    class Meta:
        verbose_name = "Производитель оборудования"
        verbose_name_plural = "Оборудование / 2 Производители оборудования"
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name} ({self.country.name})" if self.country else self.name


# ===================================================================
# Тип оборудования (справочник)
# ===================================================================

class Type(BreadcrumbsMixin, models.Model):
    """Типы оборудования (коммутатор, маршрутизатор, АТС, РРС и т.п.)"""
    parent_field = None
    name = models.CharField(max_length=30, unique=True, verbose_name="Тип оборудования")
    code = models.SlugField(
        'Код', max_length=30, unique=True,
        help_text='Латинский код для связи с классом оборудования: '
                  'switch, router, ats, rrs и т.п.',
    )
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Тип оборудования"
        verbose_name_plural = "Оборудование / 3 Типы оборудования"
        ordering = ['name']

    def __str__(self):
        return self.name


# ===================================================================
# Модели оборудования (справочник)
# ===================================================================

class Equipment(models.Model):
    """Модели оборудования (модель оборудования, привязанная к типу и производителю)"""

    type = models.ForeignKey(
        Type,
        on_delete=models.PROTECT,
        related_name='equipments',
        verbose_name='Тип оборудования',
    )
    vendor = models.ForeignKey(
        Manufacturer,
        on_delete=models.PROTECT,
        related_name='equipments',
        verbose_name='Производитель',
    )
    name = models.CharField('Наименование (модель)', max_length=255)

    is_active = models.BooleanField('Активен', default=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Модель оборудования'
        verbose_name_plural = 'Оборудование / 4 Модели оборудования'
        ordering = ['type__name', 'vendor__name', 'name']
        constraints = [
            models.UniqueConstraint(
                fields=['type', 'vendor', 'name'],
                name='unique_equipment_type_vendor_name',
            ),
        ]

    def __str__(self):
        # vendor = self.vendor.name_short or self.vendor.name
        return self.name

    @property
    def country_name(self):
        """Страна производителя (для шаблонов)."""
        if self.vendor and self.vendor.country:
            return self.vendor.country.name
        return '—'
    

# ===================================================================
# Статусы оборудования (справочник)
# ===================================================================

class Status(BreadcrumbsMixin, models.Model):
    """Статусы оборудования (в работе, сервисное обслуживание, в ремонте и т.п.)"""
    parent_field = None  # корень — родителей нет
    name = models.CharField(max_length=30, unique=True, verbose_name="Статус оборудования")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Статус оборудования"
        verbose_name_plural = "Оборудование / 5 Статусы оборудования"
        ordering = ['name']

    def __str__(self):
        return self.name

# ===================================================================
# Перечень сервисов (справочник)
# ===================================================================

class Service(BreadcrumbsMixin, models.Model):
    """Перечень сервисов (телефония, IP-телефония, передача данных, ВКС и т.п.)"""
    parent_field = None  # корень — родителей нет
    name = models.CharField(max_length=30, unique=True, verbose_name="Наименования сервисов")
    is_active = models.BooleanField(default=True, verbose_name="Активен")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Наименование сервиса"
        verbose_name_plural = "Сервисы / 1 Наименования сервисов"
        ordering = ['name']

    def __str__(self):
        return self.name


# ===================================================================
# Нарушение сервисов (справочник)
# ===================================================================

class ServiceViolation(BreadcrumbsMixin, models.Model):
    """Нарушение сервисов: Да / Нет / Частично / Неизвестно (на будущее — другие варианты)."""
    parent_field = None
    name = models.CharField('Вариант', max_length=30, unique=True)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Нарушение сервиса'
        verbose_name_plural = 'Сервисы / 2 Нарушения сервисов'
        ordering = ['name']

    def __str__(self):
        return self.name


# ===================================================================
# Типы прерывания сервисов (справочник)
# ===================================================================

class WorkType(BreadcrumbsMixin, models.Model):
    """Вид работы: плановые работы / ППР / АВР (на будущее — другие варианты)."""
    parent_field = None
    name = models.CharField('Наименование', max_length=30, unique=True)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Вид работы'
        verbose_name_plural = 'Сервисы / 3 Виды работ'
        ordering = ['name']

    def __str__(self):
        return self.name


# ===================================================================
# Подразделения Общества (справочник)
# ===================================================================

class DivisionCompany(BreadcrumbsMixin, models.Model):
    """Подразделение Общества: СИУС, УАиМО и т.д."""
    parent_field = None
    name = models.CharField('Наименование', max_length=30, unique=True)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    contact = models.TextField('Контактная информация', blank=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Подразделение Общества'
        verbose_name_plural = 'Зоны ответственности / 1 Подразделения Общества'
        ordering = ['name']

    def __str__(self):
        return self.name


# ===================================================================
# Подразделения Управления связи (справочник)
# ===================================================================

class DivisionUS(BreadcrumbsMixin, models.Model):
    """Подразделение УС: ОЭТС, ПЛС участок ... и т.д."""
    parent_field = None
    name = models.CharField('Наименование', max_length=30, unique=True)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    contact = models.TextField('Контактная информация', blank=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Подразделение УС'
        verbose_name_plural = 'Зоны ответственности / 2 Подразделения УС'
        ordering = ['name']

    def __str__(self):
        return self.name


# ===================================================================
# Контрагенты (справочник)
# ===================================================================

class Partner(BreadcrumbsMixin, models.Model):
    """Контрагент: Газпром трансгаз Сургут, Газпром телеком и т.д."""
    parent_field = None
    name = models.CharField('Наименование', max_length=100, unique=True)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    contact = models.TextField('Контактная информация', blank=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Контрагент'
        verbose_name_plural = 'Зоны ответственности / 3 Контрагенты'
        ordering = ['name']

    def __str__(self):
        return self.name


# ===================================================================
# Роли сотрудников (справочник)
# ===================================================================

class Role(BreadcrumbsMixin, models.Model):
    """Права доступа сотрудников к системе: Администратор, Ответственный за эксплуатацию, Дежурный, Гость, Руководитель — другие варианты)."""
    parent_field = None
    name = models.CharField('Наименование', max_length=30, unique=True)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Роль сотрудника'
        verbose_name_plural = 'Сотрудники / 1 Роли сотрудников'
        ordering = ['name']

    def __str__(self):
        return self.name


# ===================================================================
# Должности сотрудников (справочник)
# ===================================================================

class PostUser(BreadcrumbsMixin, models.Model):
    """Должности пользователей: инженер, ведущий инженер и т.п."""
    parent_field = None
    name = models.CharField('Наименование должности', max_length=30, unique=True)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Должность сотрудника'
        verbose_name_plural = 'Сотрудники / 2 Должности сотрудников'
        ordering = ['name']

    def __str__(self):
        return self.name


# ===================================================================
# Пользователи (справочник)
# ===================================================================

class UserDictionary(models.Model):
    """Пользователи для добавления в справочник: ФИО, должность, учётная запись, привязка к Роли)"""

    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name='userdictionary',
        verbose_name='Роль пользователя',
    )
    
    name = models.CharField('ФИО', max_length=120)
    post = models.ForeignKey(
        PostUser,
        on_delete=models.PROTECT,
        related_name='userdictionary',
        verbose_name='Должность',
    )
    division = models.ForeignKey(
        DivisionUS,
        on_delete=models.PROTECT,
        related_name='userdictionary',
        verbose_name='Подразделение',
    )
    account = models.CharField('Учётная запись', max_length=50)

    is_active = models.BooleanField('Активен', default=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Имя пользователя'
        verbose_name_plural = 'Сотрудники / 2 Имена пользователей'
        ordering = ['role__name', 'name', 'post', 'division', 'account']
        constraints = [
            models.UniqueConstraint(
                fields=['role', 'name', 'post', 'division', 'account'],
                name='unique_userdictionary_role_name_post_account',
            ),
        ]

    def __str__(self):
        """ФИО (учётная запись) — роль."""
        role = self.role.name if self.role else '—'
        return f'{self.name} ({self.account}) — {role}'.strip()


# ===================================================================
# Типы портов оборудования (справочник)
# ===================================================================

class PortType(BreadcrumbsMixin, models.Model):
    """Типы портов: Eth, E1, SFP, MGMT, Combo и т.п."""
    parent_field = None
    name = models.CharField('Наименование', max_length=30, unique=True)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Тип порта'
        verbose_name_plural = 'Оборудование / 6 Типы портов'
        ordering = ['name']

    def __str__(self):
        return self.name


# ===================================================================
# Напряжение блока питания (справочник)
# ===================================================================

class PowerVoltage(BreadcrumbsMixin, models.Model):
    """Напряжение блока питания: 220 В, 48 В, -48 В и т.п."""
    parent_field = None
    name = models.CharField('Наименование', max_length=30, unique=True)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Напряжение блока питания'
        verbose_name_plural = 'Оборудование / 7 Напряжения блоков питания'
        ordering = ['name']

    def __str__(self):
        return self.name


# ===================================================================
# Модификация оборудования (справочник)
# ===================================================================

class EquipmentModification(BreadcrumbsMixin, models.Model):
    """Модификация оборудования (версия/ревизия конкретной модели)."""
    parent_field = None
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.PROTECT,
        related_name='modifications',
        verbose_name='Модель оборудования',
        null=True,
        blank=True
    )
    name = models.CharField('Наименование', max_length=50)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Модификация оборудования'
        verbose_name_plural = 'Оборудование / 8 Модификации оборудования'
        ordering = ['equipment__name', 'name']
        constraints = [
            models.UniqueConstraint(
                fields=['equipment', 'name'],
                name='unique_modification_per_equipment',
            ),
        ]

    def __str__(self):
        if self.equipment_id:
            return f'{self.equipment.name} — {self.name}'
        return self.name


# ===================================================================
# Тип места установки оборудования (справочник)
# ===================================================================

class LocationType(BreadcrumbsMixin, models.Model):
    """Тип места установки: ТК-шкаф, Блок-бокс, Склад, Кабинет и т.п."""
    parent_field = None
    name = models.CharField('Наименование', max_length=30, unique=True)
    is_active = models.BooleanField('Активен', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    comment = models.TextField('Примечание', blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Тип места установки'
        verbose_name_plural = 'Месторасположение / 8 Типы мест установки'
        ordering = ['name']

    def __str__(self):
        return self.name
