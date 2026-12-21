from django import forms
from django.core.exceptions import ValidationError

from app_dictionary.forms import BootstrapFormMixin
from app_dictionary.models import (
    Equipment, Manufacturer, TelecomBox, Room, Building, Area,
    DivisionCompany, DivisionUS, Partner,
    PortType, PowerVoltage, EquipmentModification, LocationType, Type,
)

from .models import EquipmentItem, Switch, EquipmentPort, PowerSupplyUnit, MovementHistory, Router


# ===================================================================
# Базовая форма единицы оборудования (общая часть)
# ===================================================================

class EquipmentItemForm(BootstrapFormMixin, forms.ModelForm):
    """
    Общая часть формы единицы оборудования.
    Поля места установки и зоны ответственности НЕ показываются напрямую —
    вместо них read-only display + скрытые поля (location_type/telecom_box/...,
    responsible_*) и модалы выбора.
    """
    location_display = forms.CharField(
        label='Место установки', required=False,
        widget=forms.TextInput(attrs={'readonly': True, 'class': 'form-control'}),
    )
    responsibility_display = forms.CharField(
        label='Зона ответственности', required=False,
        widget=forms.TextInput(attrs={'readonly': True, 'class': 'form-control'}),
    )

    class Meta:
        model = EquipmentItem
        fields = [
            'equipment', 'modification',
            'inventory_number', 'serial_number',
            'location_type',
            'telecom_box', 'room', 'building', 'area', 'location_note',
            'manufacture_date', 'commissioning_date',
            'responsible_division_company', 'responsible_division_us', 'responsible_partner',
            'is_active', 'comment',
        ]
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
            'manufacture_date': forms.DateInput(
                format='%Y-%m-%d',
                attrs={'type': 'date'},
            ),
            'commissioning_date': forms.DateInput(
                format='%Y-%m-%d',
                attrs={'type': 'date'},
            ),
            'location_type': forms.HiddenInput(),
            'telecom_box': forms.HiddenInput(),
            'room': forms.HiddenInput(),
            'building': forms.HiddenInput(),
            'area': forms.HiddenInput(),
            'responsible_division_company': forms.HiddenInput(),
            'responsible_division_us': forms.HiddenInput(),
            'responsible_partner': forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['equipment'].queryset = Equipment.objects.filter(is_active=True)
        self.fields['modification'].queryset = EquipmentModification.objects.filter(is_active=True)
        self.fields['location_type'].queryset = LocationType.objects.filter(is_active=True)
        self.fields['location_type'].required = False          # ← ключевая строка

        self.fields['telecom_box'].queryset = TelecomBox.objects.all()
        self.fields['room'].queryset = Room.objects.all()
        self.fields['building'].queryset = Building.objects.all()
        self.fields['area'].queryset = Area.objects.all()

        self.fields['responsible_division_company'].queryset = DivisionCompany.objects.all()
        self.fields['responsible_division_us'].queryset = DivisionUS.objects.all()
        self.fields['responsible_partner'].queryset = Partner.objects.all()

        self.fields['location_display'].required = False
        self.fields['responsibility_display'].required = False

        inst = self.instance
        if inst and inst.pk:
            self.fields['location_display'].initial = inst.location_display
            self.fields['responsibility_display'].initial = inst.responsibility_display

    def clean(self):
        cleaned = super().clean()

        # 1) место установки: не более одного уровня
        levels = [
            cleaned.get('telecom_box'),
            cleaned.get('room'),
            cleaned.get('building'),
            cleaned.get('area'),
        ]
        if sum(1 for x in levels if x) > 1:
            raise ValidationError(
                'Уровень места установки должен быть указан не более одного раза.'
            )

        # Автоподстановка location_type, если пуст, но выбран уровень иерархии
        if not cleaned.get('location_type'):
            lt = None
            if cleaned.get('telecom_box'):
                lt = (LocationType.objects.filter(is_active=True, name__iexact='ТК-шкаф').first()
                      or LocationType.objects.filter(is_active=True).first())
            elif cleaned.get('room'):
                lt = (LocationType.objects.filter(is_active=True, name__iexact='Помещение').first()
                      or LocationType.objects.filter(is_active=True).first())
            elif cleaned.get('building'):
                lt = (LocationType.objects.filter(is_active=True, name__iexact='Здание').first()
                      or LocationType.objects.filter(is_active=True).first())
            elif cleaned.get('area'):
                lt = (LocationType.objects.filter(is_active=True, name__iexact='Площадка').first()
                      or LocationType.objects.filter(is_active=True).first())
            if lt:
                cleaned['location_type'] = lt

        # 2) зона ответственности: не более одной
        resp = [
            cleaned.get('responsible_division_company'),
            cleaned.get('responsible_division_us'),
            cleaned.get('responsible_partner'),
        ]
        if sum(1 for x in resp if x) > 1:
            raise ValidationError(
                'Зона ответственности должна быть указана не более чем одним способом.'
            )

        return cleaned


# ===================================================================
# Коммутатор
# ===================================================================

class SwitchForm(EquipmentItemForm):
    class Meta(EquipmentItemForm.Meta):
        model = Switch

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # manufacturer НЕ в форме — поле заполняется автоматически из equipment.vendor
        # (в EquipmentItem.save()).

        # Только модели оборудования, у которых type.code == 'switch'
        self.fields['equipment'].queryset = Equipment.objects.filter(
            type__code='switch', is_active=True,
        )

        # modification — только для выбранной модели (если задана)
        eq_id = None
        if self.is_bound:
            eq_id = self.data.get('equipment')
        elif self.instance and self.instance.equipment_id:
            eq_id = self.instance.equipment_id

        if eq_id and str(eq_id).isdigit():
            self.fields['modification'].queryset = EquipmentModification.objects.filter(
                equipment_id=int(eq_id), is_active=True,
            ).order_by('name')
        else:
            self.fields['modification'].queryset = EquipmentModification.objects.none()

    def save(self, commit=True):
        obj = super().save(commit=False)
        if not obj.item_type_id:
            t = Type.objects.filter(code='switch').first()
            if t:
                obj.item_type = t
        if commit:
            obj.save()
            self.save_m2m()
        return obj

    def clean(self):
        cleaned = super().clean()
        print('=== SwitchForm.clean ===')
        print('cleaned_data:', cleaned)
        print('errors:', self.errors)
        return cleaned


# ===================================================================
# Формсеты портов и блоков питания
# ===================================================================

EquipmentPortFormSet = forms.inlineformset_factory(
    EquipmentItem, EquipmentPort,
    fields=['port_type', 'number', 'is_used', 'comment'],
    extra=0, can_delete=True,
    widgets={
        'comment': forms.Textarea(attrs={'rows': 1}),
    },
)


class PowerSupplyUnitForm(forms.ModelForm):
    """Форма БП: slot_number — скрытое, необязательное (автонумерация в clean формсета)."""
    class Meta:
        model = PowerSupplyUnit
        fields = ['slot_number', 'voltage', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 1}),
            'slot_number': forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['slot_number'].required = False


class BasePowerSupplyUnitFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()

        # Собираем занятые номера среди «живых» форм (без DELETE)
        used = set()
        for f in self.forms:
            if not getattr(f, 'cleaned_data', None):
                continue
            if f.cleaned_data.get('DELETE'):
                continue
            sn = f.cleaned_data.get('slot_number')
            if sn:
                used.add(sn)

        # Свободная нумерация для пустых
        next_num = 1
        for f in self.forms:
            if not getattr(f, 'cleaned_data', None):
                continue
            if f.cleaned_data.get('DELETE'):
                continue
            sn = f.cleaned_data.get('slot_number')
            if not sn:
                while next_num in used:
                    next_num += 1
                f.cleaned_data['slot_number'] = next_num
                used.add(next_num)
                next_num += 1


PowerSupplyUnitFormSet = forms.inlineformset_factory(
    EquipmentItem, PowerSupplyUnit,
    form=PowerSupplyUnitForm,
    formset=BasePowerSupplyUnitFormSet,
    fields=['slot_number', 'voltage', 'comment'],
    extra=0, can_delete=True,
)


# ===================================================================
# Перемещение оборудования
# ===================================================================

class MoveEquipmentForm(BootstrapFormMixin, forms.ModelForm):
    """
    Форма перемещения: фиксирует новое место + причину + ответственного.
    Старое место берётся из текущего EquipmentItem и сохраняется в from_*.
    """
    location_display = forms.CharField(
        label='Новое место установки', required=False,
        widget=forms.TextInput(attrs={'readonly': True, 'class': 'form-control'}),
    )
    responsibility_display = forms.CharField(
        label='Зона ответственности', required=False,
        widget=forms.TextInput(attrs={'readonly': True, 'class': 'form-control'}),
    )

    class Meta:
        model = MovementHistory
        fields = [
            'to_location_type',
            'to_telecom_box', 'to_room', 'to_building', 'to_area', 'to_note',
            'reason',
            'responsible_division_company', 'responsible_division_us', 'responsible_partner',
            'comment',
        ]
        widgets = {
            'reason': forms.Textarea(attrs={'rows': 3}),
            'comment': forms.Textarea(attrs={'rows': 3}),
            'to_location_type': forms.HiddenInput(),
            'to_telecom_box': forms.HiddenInput(),
            'to_room': forms.HiddenInput(),
            'to_building': forms.HiddenInput(),
            'to_area': forms.HiddenInput(),
            'responsible_division_company': forms.HiddenInput(),
            'responsible_division_us': forms.HiddenInput(),
            'responsible_partner': forms.HiddenInput(),
        }

    def __init__(self, *args, equipment_item=None, **kwargs):
        self.equipment_item = equipment_item
        super().__init__(*args, **kwargs)

        self.fields['to_location_type'].queryset = LocationType.objects.filter(is_active=True)
        self.fields['to_location_type'].required = False

        self.fields['to_telecom_box'].queryset = TelecomBox.objects.all()
        self.fields['to_room'].queryset = Room.objects.all()
        self.fields['to_building'].queryset = Building.objects.all()
        self.fields['to_area'].queryset = Area.objects.all()

        self.fields['responsible_division_company'].queryset = DivisionCompany.objects.all()
        self.fields['responsible_division_us'].queryset = DivisionUS.objects.all()
        self.fields['responsible_partner'].queryset = Partner.objects.all()

        self.fields['location_display'].required = False
        self.fields['responsibility_display'].required = False

    def clean(self):
        cleaned = super().clean()

        levels = [
            cleaned.get('to_telecom_box'),
            cleaned.get('to_room'),
            cleaned.get('to_building'),
            cleaned.get('to_area'),
        ]
        if sum(1 for x in levels if x) > 1:
            raise ValidationError(
                'Новое место установки должно содержать не более одного уровня иерархии.'
            )

        # Автоподстановка to_location_type, если пуст, но выбран уровень
        if not cleaned.get('to_location_type'):
            lt = None
            if cleaned.get('to_telecom_box'):
                lt = (LocationType.objects.filter(is_active=True, name__iexact='ТК-шкаф').first()
                      or LocationType.objects.filter(is_active=True).first())
            elif cleaned.get('to_room'):
                lt = (LocationType.objects.filter(is_active=True, name__iexact='Помещение').first()
                      or LocationType.objects.filter(is_active=True).first())
            elif cleaned.get('to_building'):
                lt = (LocationType.objects.filter(is_active=True, name__iexact='Здание').first()
                      or LocationType.objects.filter(is_active=True).first())
            elif cleaned.get('to_area'):
                lt = (LocationType.objects.filter(is_active=True, name__iexact='Площадка').first()
                      or LocationType.objects.filter(is_active=True).first())
            if lt:
                cleaned['to_location_type'] = lt

        resp = [
            cleaned.get('responsible_division_company'),
            cleaned.get('responsible_division_us'),
            cleaned.get('responsible_partner'),
        ]
        if sum(1 for x in resp if x) > 1:
            raise ValidationError(
                'Зона ответственности должна быть указана не более чем одним способом.'
            )
        return cleaned


class RouterForm(EquipmentItemForm):
    class Meta(EquipmentItemForm.Meta):
        model = Router

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Только модели оборудования, у которых type.code == 'router'
        self.fields['equipment'].queryset = Equipment.objects.filter(
            type__code='router', is_active=True,
        )

        # modification — только для выбранной модели (если задана)
        eq_id = None
        if self.is_bound:
            eq_id = self.data.get('equipment')
        elif self.instance and self.instance.equipment_id:
            eq_id = self.instance.equipment_id

        if eq_id and str(eq_id).isdigit():
            self.fields['modification'].queryset = EquipmentModification.objects.filter(
                equipment_id=int(eq_id), is_active=True,
            ).order_by('name')
        else:
            self.fields['modification'].queryset = EquipmentModification.objects.none()

    def save(self, commit=True):
        obj = super().save(commit=False)
        if not obj.item_type_id:
            t = Type.objects.filter(code='router').first()
            if t:
                obj.item_type = t
        if commit:
            obj.save()
            self.save_m2m()
        return obj
